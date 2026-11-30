"""Multi-pollutant OpenAQ v3 ingestion (backfill + lookback incremental) into Bronze."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from airwatch.config import get_pipeline_config, get_settings
from airwatch.db import fetch_all, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run
from airwatch.quality.contracts import AQMeasurementContract
from airwatch.sources.openaq import OpenAQClient
from pydantic import ValidationError

logger = setup_logging("airwatch.pipelines.ingest_aq")


def parse_openaq_hours(
    location_id: int,
    sensor_id: int,
    parameter: str,
    unit: str,
    raw_items: list[dict[str, Any]],
) -> tuple[list[tuple[Any, ...]], int]:
    """Validate OpenAQ hourly payloads against the Bronze AQ data contract."""
    valid_rows: list[tuple[Any, ...]] = []
    rejected = 0
    for item in raw_items:
        try:
            ts_str = item["period"]["datetimeFrom"]["utc"]
            val = item["value"]
            if val is None:
                continue
            contract = AQMeasurementContract(
                location_id=location_id,
                sensor_id=sensor_id,
                parameter=parameter,  # type: ignore[arg-type]
                unit=unit or "µg/m³",
                ts_utc=datetime.fromisoformat(ts_str.replace("Z", "+00:00")),
                value=float(val),
            )
            valid_rows.append(
                (
                    contract.location_id,
                    contract.sensor_id,
                    contract.parameter,
                    contract.unit,
                    contract.ts_utc,
                    contract.value,
                    "openaq_v3",
                )
            )
        except (KeyError, TypeError, ValueError, ValidationError):
            rejected += 1
    return valid_rows, rejected


def ingest_air_quality(backfill_days_override: int | None = None) -> dict[str, int]:
    """Ingest monitored stations' multi-pollutant hours incrementally with lookback recovery."""
    cfg = get_pipeline_config()
    ing_cfg = cfg["ingest"]
    target_params = cfg["selection"]["target_pollutants"]
    settings = get_settings()
    if not settings.openaq_api_key:
        raise ValueError("OPENAQ_API_KEY is required for OpenAQ ingestion.")

    backfill_days = backfill_days_override or int(ing_cfg["backfill_days"])
    lookback_hours = int(ing_cfg["lookback_hours"])
    page_size = int(ing_cfg["openaq_page_size"])

    with track_pipeline_run("ingest_air_quality", source_name="openaq_v3") as tracker:
        targets = fetch_all(
            """
            SELECT location_id, name, city, sensor_map
            FROM bronze.raw_stations
            WHERE is_monitored = TRUE
            ORDER BY city, location_id
            """
        )
        if not targets:
            raise RuntimeError("No monitored stations found. Run `airwatch sync-stations` first.")

        now_utc = datetime.now(timezone.utc)
        backfill_start = now_utc - timedelta(days=backfill_days)
        sensors_ok = 0
        sensors_failed = 0
        total_inserted = 0
        total_rejected = 0

        with OpenAQClient(
            api_key=settings.openaq_api_key,
            pause_seconds=float(ing_cfg["openaq_pause_seconds"]),
            timeout_seconds=float(ing_cfg["timeout_seconds"]),
        ) as client:
            for st in targets:
                location_id = int(st["location_id"])
                sensor_map: dict[str, list[int]] = st["sensor_map"] or {}

                # Check latest timestamp per sensor
                with get_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """
                            SELECT sensor_id, MAX(ts_utc)
                            FROM bronze.raw_aq_measurements
                            WHERE location_id = %s
                            GROUP BY sensor_id
                            """,
                            (location_id,),
                        )
                        existing = dict(cur.fetchall())

                for param in target_params:
                    sensor_ids = sensor_map.get(param) or []
                    if not sensor_ids:
                        continue
                    # Pick most recently active or first listed sensor per pollutant at station
                    for sensor_id in sensor_ids[:1]:
                        last_ts = existing.get(sensor_id)
                        if last_ts is not None:
                            start_utc = max(
                                last_ts - timedelta(hours=lookback_hours),
                                backfill_start,
                            )
                        else:
                            start_utc = backfill_start

                        try:
                            raw_items = client.fetch_sensor_hours(
                                sensor_id=sensor_id,
                                start_utc=start_utc,
                                end_utc=now_utc,
                                page_size=page_size,
                            )
                            unit = (
                                ((raw_items[0].get("parameter") or {}).get("units"))
                                if raw_items
                                else "µg/m³"
                            )
                            rows, rejected = parse_openaq_hours(
                                location_id, sensor_id, param, unit, raw_items
                            )
                            total_rejected += rejected
                            if rows:
                                with get_conn() as conn:
                                    with conn.cursor() as cur:
                                        cur.executemany(
                                            """
                                            INSERT INTO bronze.raw_aq_measurements
                                                (location_id, sensor_id, parameter, unit, ts_utc, value, source)
                                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                                            ON CONFLICT (location_id, sensor_id, ts_utc) DO UPDATE SET
                                                value = EXCLUDED.value,
                                                ingested_at = NOW()
                                            """,
                                            rows,
                                        )
                                        max_ts = max(r[4] for r in rows)
                                        cur.execute(
                                            """
                                            INSERT INTO bronze.ingestion_watermarks
                                                (source_name, entity_key, last_ts_utc, updated_at)
                                            VALUES ('openaq_v3', %s, %s, NOW())
                                            ON CONFLICT (source_name, entity_key) DO UPDATE SET
                                                last_ts_utc = GREATEST(
                                                    bronze.ingestion_watermarks.last_ts_utc,
                                                    EXCLUDED.last_ts_utc
                                                ),
                                                updated_at = NOW()
                                            """,
                                            (f"{location_id}:{sensor_id}", max_ts),
                                        )
                                    conn.commit()
                                total_inserted += len(rows)
                            sensors_ok += 1
                        except Exception as exc:
                            sensors_failed += 1
                            logger.warning(
                                "Failed sensor=%s (%s, %s): %s",
                                sensor_id,
                                st["city"],
                                param,
                                exc,
                            )

                logger.info(
                    "Station synced: %-12s | %-34s | total_rows=%d",
                    st["city"],
                    st["name"][:34],
                    total_inserted,
                )

        tracker.add_metric("rows_ingested", total_inserted)
        tracker.add_metric("rows_rejected", total_rejected)
        tracker.add_metric("sensors_ok", sensors_ok)
        tracker.add_metric("sensors_failed", sensors_failed)

        if sensors_failed > 0 and sensors_ok == 0:
            raise RuntimeError("All OpenAQ sensors failed during ingestion.")

        return {
            "rows_ingested": total_inserted,
            "rows_rejected": total_rejected,
            "sensors_ok": sensors_ok,
            "sensors_failed": sensors_failed,
        }
