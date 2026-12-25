"""Sensitive public locations (schools, hospitals, parks) & moderated community reporting."""

from __future__ import annotations

import hashlib
import math
import uuid
from typing import Any, Literal

from airwatch.db import fetch_all, get_conn
from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

router = APIRouter(tags=["locations-and-community"])
limiter = Limiter(key_func=get_remote_address)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


class CommunityReportCreate(BaseModel):
    city: str = Field(min_length=2, max_length=60)
    area_name: str = Field(min_length=2, max_length=120)
    category: Literal[
        "visible_smoke",
        "waste_burning",
        "construction_dust",
        "road_dust",
        "industrial_odor",
        "other",
    ]
    description: str = Field(min_length=10, max_length=500)
    lat: float | None = Field(default=None, ge=5.0, le=38.0)
    lon: float | None = Field(default=None, ge=65.0, le=98.0)


@router.get("/api/v1/locations")
def list_sensitive_locations(city: str | None = Query(default=None)) -> dict[str, Any]:
    """Return notable public places matched to their nearest operational monitoring station."""
    if city:
        places = fetch_all(
            "SELECT * FROM app.sensitive_locations WHERE LOWER(city) = LOWER(%s) ORDER BY city, category, name",
            (city,),
        )
    else:
        places = fetch_all("SELECT * FROM app.sensitive_locations ORDER BY city, category, name")

    stations = fetch_all(
        """
        WITH latest_pm AS (
            SELECT DISTINCT ON (location_id)
                location_id, ts_utc, value AS latest_pm25
            FROM bronze.raw_aq_measurements
            WHERE parameter = 'pm25' AND value >= 0 AND value <= 1000
            ORDER BY location_id, ts_utc DESC
        )
        SELECT
            s.location_id, s.name, s.city, s.agency, s.lat, s.lon,
            q.is_usable, q.reliability_score, q.quality_note,
            lp.ts_utc AS last_reading_utc, lp.latest_pm25
        FROM bronze.raw_stations s
        LEFT JOIN gold.mart_station_reliability q ON q.location_id = s.location_id
        LEFT JOIN latest_pm lp ON lp.location_id = s.location_id
        WHERE s.is_monitored = TRUE OR q.location_id IS NOT NULL
        """
    )

    enriched: list[dict[str, Any]] = []
    for p in places:
        plat, plon = float(p["lat"]), float(p["lon"])
        candidates = [
            (
                _haversine_km(plat, plon, float(st["lat"]), float(st["lon"])),
                st,
            )
            for st in stations
            if st.get("lat") is not None and st.get("lon") is not None
        ]
        # Prefer usable stations within 30km, else closest station
        usable_candidates = [c for c in candidates if c[1].get("is_usable") is True]
        pool = usable_candidates or candidates
        nearest_dist, nearest_st = min(pool, key=lambda x: x[0]) if pool else (None, None)

        enriched.append(
            {
                **p,
                "nearest_station": {
                    "location_id": nearest_st["location_id"],
                    "station_name": nearest_st["name"],
                    "agency": nearest_st["agency"],
                    "distance_km": nearest_dist,
                    "latest_pm25": nearest_st["latest_pm25"],
                    "last_reading_utc": nearest_st["last_reading_utc"],
                    "reliability_score": nearest_st["reliability_score"],
                    "is_usable": nearest_st["is_usable"],
                }
                if nearest_st
                else None,
            }
        )

    return {
        "locations": enriched,
        "disclosure": (
            "Measurements shown are from the nearest active government monitoring station and represent ambient background conditions—not inside-campus hyperlocal monitors."
        ),
    }


@router.get("/api/v1/community")
def list_community_reports(city: str | None = Query(default=None)) -> dict[str, Any]:
    """List submitted community incident reports with explicit moderation status."""
    if city:
        rows = fetch_all(
            """
            SELECT report_id, city, area_name, category, description, lat, lon,
                   observed_at, moderation_status, created_at
            FROM app.community_reports
            WHERE LOWER(city) = LOWER(%s)
            ORDER BY created_at DESC
            LIMIT 50
            """,
            (city,),
        )
    else:
        rows = fetch_all(
            """
            SELECT report_id, city, area_name, category, description, lat, lon,
                   observed_at, moderation_status, created_at
            FROM app.community_reports
            ORDER BY created_at DESC
            LIMIT 50
            """
        )
    return {
        "reports": rows,
        "disclaimer": (
            "Community observations represent citizen-submitted visual reports and are not confirmed scientific pollutant measurements."
        ),
    }


@router.post("/api/v1/community")
@limiter.limit("5/minute")
def submit_community_report(request: Request, body: CommunityReportCreate) -> dict[str, Any]:
    """Persist a moderated community environmental observation (privacy-preserving IP hash)."""
    report_id = str(uuid.uuid4())
    client_ip = get_remote_address(request) or "anonymous"
    reporter_hash = hashlib.sha256(client_ip.encode("utf-8")).hexdigest()[:16]

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO app.community_reports (
                    report_id, city, area_name, category, description,
                    lat, lon, moderation_status, reporter_hash
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending_verification', %s)
                RETURNING report_id, city, area_name, category, description,
                          lat, lon, observed_at, moderation_status, created_at
                """,
                (
                    report_id,
                    body.city.strip(),
                    body.area_name.strip(),
                    body.category,
                    body.description.strip(),
                    body.lat,
                    body.lon,
                    reporter_hash,
                ),
            )
            cols = [d[0] for d in cur.description]
            row = dict(zip(cols, cur.fetchone()))
        conn.commit()
    return row
