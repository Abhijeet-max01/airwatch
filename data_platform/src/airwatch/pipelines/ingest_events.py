"""NASA EONET Wildfire & Dust/Haze event ingestion into Bronze."""

from __future__ import annotations

from airwatch.config import get_pipeline_config
from airwatch.db import get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run
from airwatch.sources.nasa_eonet import NasaEonetClient
from psycopg.types.json import Jsonb

logger = setup_logging("airwatch.pipelines.ingest_events")


def ingest_environmental_events() -> int:
    """Fetch wildfire & dust/haze hazard events from NASA EONET into `bronze.raw_env_events`."""
    days_back = int(get_pipeline_config()["ingest"]["eonet_days_back"])

    with track_pipeline_run("ingest_env_events", source_name="nasa_eonet") as tracker:
        with NasaEonetClient() as client:
            events = client.fetch_events(
                categories="wildfires,dustHaze",
                days=days_back,
                status="all",
                limit=300,
            )

        if events:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    for ev in events:
                        cur.execute(
                            """
                            INSERT INTO bronze.raw_env_events (
                                event_id, source, title, category, status, event_date,
                                lat, lon, magnitude_value, magnitude_unit, source_url, raw_payload
                            ) VALUES (%s, 'nasa_eonet', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (event_id) DO UPDATE SET
                                status = EXCLUDED.status,
                                event_date = EXCLUDED.event_date,
                                lat = EXCLUDED.lat,
                                lon = EXCLUDED.lon,
                                magnitude_value = EXCLUDED.magnitude_value,
                                raw_payload = EXCLUDED.raw_payload,
                                ingested_at = NOW()
                            """,
                            (
                                ev["event_id"],
                                ev["title"],
                                ev["category"],
                                ev["status"],
                                ev["event_date"],
                                ev["lat"],
                                ev["lon"],
                                ev["magnitude_value"],
                                ev["magnitude_unit"],
                                ev["source_url"],
                                Jsonb(ev["raw_payload"]),
                            ),
                        )
                conn.commit()

        tracker.add_metric("rows_ingested", len(events))
        logger.info("Synced %d environmental events from NASA EONET.", len(events))
        return len(events)
