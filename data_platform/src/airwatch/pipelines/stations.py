"""City seeding, OpenAQ station discovery, spatial city resolution, and elevation enrichment."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from airwatch.config import get_pipeline_config, get_settings
from airwatch.db import get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run
from airwatch.sources.open_meteo import OpenMeteoClient
from airwatch.sources.openaq import TARGET_PARAMETERS, OpenAQClient
from psycopg.types.json import Jsonb

logger = setup_logging("airwatch.pipelines.stations")


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 points in kilometers."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def parse_city_agency(
    name: str,
    locality: str | None,
    lat: float,
    lon: float,
    cities_cfg: dict[str, dict[str, Any]],
) -> tuple[str | None, str | None]:
    """Resolve canonical Indian city and monitoring agency using aliases + spatial proximity."""
    agency: str | None = None
    candidate_city: str | None = None

    if "," in name:
        tail = name.rsplit(",", 1)[1].strip()
        parts = tail.split(" - ")
        candidate_city = parts[0].strip()
        agency = parts[1].strip() if len(parts) > 1 else None

    haystack = " ".join(filter(None, [name, locality, candidate_city])).lower()

    # 1. Nearest curated city within 45 km wins (handles NCR / Mumbai MMR / station naming quirks)
    best_city: str | None = None
    best_dist = 45.0
    for city_name, meta in cities_cfg.items():
        dist = haversine_km(lat, lon, float(meta["lat"]), float(meta["lon"]))
        if dist <= best_dist:
            best_dist = dist
            best_city = city_name
    if best_city:
        return best_city, agency

    # 2. Alias match on name/locality
    for city_name, meta in cities_cfg.items():
        for alias in meta.get("aliases", []):
            if alias.lower() in haystack:
                return city_name, agency

    # 3. Fallback parsed city string
    if candidate_city and len(candidate_city) >= 3:
        return candidate_city, agency
    if locality and len(locality) >= 3:
        return locality.strip(), agency
    return None, agency


def sync_cities() -> int:
    """Seed `bronze.raw_cities` from config and enrich with Open-Meteo elevation."""
    cities_cfg = get_pipeline_config()["cities"]
    city_names = list(cities_cfg.keys())
    coords = [(float(cities_cfg[c]["lat"]), float(cities_cfg[c]["lon"])) for c in city_names]

    elevations: list[float | None] = [None] * len(city_names)
    try:
        with OpenMeteoClient() as om:
            elevations = om.fetch_elevations(coords)
    except Exception as exc:
        logger.warning("Elevation lookup skipped due to error: %s", exc)

    with get_conn() as conn:
        with conn.cursor() as cur:
            for idx, city in enumerate(city_names):
                m = cities_cfg[city]
                cur.execute(
                    """
                    INSERT INTO bronze.raw_cities
                        (city, state, region, lat, lon, elevation_m, population_millions, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (city) DO UPDATE SET
                        state = EXCLUDED.state,
                        region = EXCLUDED.region,
                        lat = EXCLUDED.lat,
                        lon = EXCLUDED.lon,
                        elevation_m = COALESCE(EXCLUDED.elevation_m, bronze.raw_cities.elevation_m),
                        population_millions = EXCLUDED.population_millions,
                        updated_at = NOW()
                    """,
                    (
                        city,
                        m["state"],
                        m["region"],
                        float(m["lat"]),
                        float(m["lon"]),
                        elevations[idx],
                        float(m["population_millions"]),
                    ),
                )
        conn.commit()
    logger.info("Synced %d canonical cities into bronze.raw_cities.", len(city_names))
    return len(city_names)


def sync_stations() -> dict[str, int]:
    """Discover OpenAQ Indian stations, resolve cities, upsert `bronze.raw_stations`, and mark targets."""
    cfg = get_pipeline_config()
    cities_cfg = cfg["cities"]
    sel = cfg["selection"]
    settings = get_settings()

    with track_pipeline_run("sync_stations", source_name="openaq_v3") as tracker:
        sync_cities()

        if not settings.openaq_api_key:
            raise ValueError("OPENAQ_API_KEY is required to discover OpenAQ stations.")

        with OpenAQClient(
            api_key=settings.openaq_api_key,
            pause_seconds=float(cfg["ingest"]["openaq_pause_seconds"]),
            timeout_seconds=float(cfg["ingest"]["timeout_seconds"]),
        ) as client:
            locations = client.list_indian_locations()

        cutoff = datetime.now(timezone.utc) - timedelta(days=3)
        parsed_rows: list[dict[str, Any]] = []

        for loc in locations:
            coords = loc.get("coordinates") or {}
            lat, lon = coords.get("latitude"), coords.get("longitude")
            if lat is None or lon is None:
                continue

            sensor_map: dict[str, list[int]] = {}
            for sensor in loc.get("sensors") or []:
                param_name = ((sensor.get("parameter") or {}).get("name") or "").lower()
                if param_name in TARGET_PARAMETERS:
                    sensor_map.setdefault(param_name, []).append(int(sensor["id"]))
            if not sensor_map:
                continue

            last_utc_raw = (loc.get("datetimeLast") or {}).get("utc")
            last_dt = (
                datetime.fromisoformat(last_utc_raw.replace("Z", "+00:00"))
                if last_utc_raw
                else None
            )
            is_active = bool(last_dt and last_dt >= cutoff)

            city, agency = parse_city_agency(
                str(loc.get("name") or ""),
                loc.get("locality"),
                float(lat),
                float(lon),
                cities_cfg,
            )
            parsed_rows.append(
                {
                    "location_id": int(loc["id"]),
                    "name": str(loc.get("name") or f"Station {loc['id']}"),
                    "city": city,
                    "locality": loc.get("locality"),
                    "agency": agency,
                    "provider": (loc.get("provider") or {}).get("name"),
                    "lat": float(lat),
                    "lon": float(lon),
                    "parameters": sorted(sensor_map.keys()),
                    "sensor_map": sensor_map,
                    "last_utc": last_dt,
                    "is_active": is_active,
                    "raw_payload": {
                        "id": loc.get("id"),
                        "name": loc.get("name"),
                        "timezone": loc.get("timezone"),
                        "country": (loc.get("country") or {}).get("code"),
                    },
                }
            )

        with get_conn() as conn:
            with conn.cursor() as cur:
                for row in parsed_rows:
                    cur.execute(
                        """
                        INSERT INTO bronze.raw_stations (
                            location_id, name, city, locality, agency, provider,
                            lat, lon, parameters, sensor_map, last_utc, is_active,
                            raw_payload, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                        ON CONFLICT (location_id) DO UPDATE SET
                            name = EXCLUDED.name,
                            city = EXCLUDED.city,
                            locality = EXCLUDED.locality,
                            agency = EXCLUDED.agency,
                            provider = EXCLUDED.provider,
                            lat = EXCLUDED.lat,
                            lon = EXCLUDED.lon,
                            parameters = EXCLUDED.parameters,
                            sensor_map = EXCLUDED.sensor_map,
                            last_utc = EXCLUDED.last_utc,
                            is_active = EXCLUDED.is_active,
                            raw_payload = EXCLUDED.raw_payload,
                            updated_at = NOW()
                        """,
                        (
                            row["location_id"],
                            row["name"],
                            row["city"],
                            row["locality"],
                            row["agency"],
                            row["provider"],
                            row["lat"],
                            row["lon"],
                            row["parameters"],
                            Jsonb(row["sensor_map"]),
                            row["last_utc"],
                            row["is_active"],
                            Jsonb(row["raw_payload"]),
                        ),
                    )

                # Reset and select top monitored stations across curated + top active cities
                cur.execute("UPDATE bronze.raw_stations SET is_monitored = FALSE;")
                cur.execute(
                    """
                    WITH frozen AS (
                        SELECT location_id
                        FROM ml.anomaly_events
                        WHERE parameter = 'pm25'
                        GROUP BY location_id
                        HAVING COUNT(*) FILTER (WHERE stuck_flag) > %(frozen)s * GREATEST(COUNT(*), 1)
                    ),
                    ranked_cities AS (
                        SELECT s.city,
                               BOOL_OR(c.city IS NOT NULL) AS is_curated,
                               COUNT(*) AS active_count
                        FROM bronze.raw_stations s
                        LEFT JOIN bronze.raw_cities c ON c.city = s.city
                        WHERE s.is_active
                          AND s.city IS NOT NULL
                          AND 'pm25' = ANY(s.parameters)
                        GROUP BY s.city
                        ORDER BY is_curated DESC, active_count DESC, s.city
                        LIMIT %(max_cities)s
                    ),
                    ranked_stations AS (
                        SELECT s.location_id,
                               ROW_NUMBER() OVER (
                                   PARTITION BY s.city
                                   ORDER BY cardinality(s.parameters) DESC, s.last_utc DESC NULLS LAST, s.location_id
                               ) AS rn
                        FROM bronze.raw_stations s
                        JOIN ranked_cities rc ON rc.city = s.city
                        WHERE s.is_active
                          AND 'pm25' = ANY(s.parameters)
                          AND s.location_id NOT IN (SELECT location_id FROM frozen)
                    )
                    UPDATE bronze.raw_stations s
                    SET is_monitored = TRUE
                    FROM ranked_stations rs
                    WHERE s.location_id = rs.location_id
                      AND rs.rn <= %(per_city)s;
                    """,
                    {
                        "frozen": float(sel["max_frozen_share"]),
                        "max_cities": int(sel["max_cities"]),
                        "per_city": int(sel["stations_per_city"]),
                    },
                )
                cur.execute(
                    "SELECT COUNT(*), COUNT(*) FILTER (WHERE is_active), COUNT(*) FILTER (WHERE is_monitored) FROM bronze.raw_stations"
                )
                total, active, monitored = cur.fetchone()
            conn.commit()

        tracker.add_metric("rows_ingested", len(parsed_rows))
        tracker.add_metric("stations_total", total)
        tracker.add_metric("stations_active", active)
        tracker.add_metric("stations_monitored", monitored)
        logger.info(
            "Stations synced: total=%d active=%d monitored=%d",
            total,
            active,
            monitored,
        )
        return {"total": total, "active": active, "monitored": monitored}
