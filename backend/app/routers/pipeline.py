"""Pipeline observability, Medallion lineage, DQ checks, and admin triggers."""

from __future__ import annotations

from typing import Any

from airwatch.db import fetch_all, fetch_one
from airwatch.pipelines.ingest_events import ingest_environmental_events
from airwatch.pipelines.ingest_weather import ingest_weather_and_satellite
from airwatch.quality.checks import run_quality_checks
from fastapi import APIRouter, BackgroundTasks, Depends

from app.dependencies import require_admin_key
from app.schemas.models import PipelineTriggerRequest

router = APIRouter(prefix="/api/v1/pipeline", tags=["pipeline-observability"])


@router.get("/status")
def get_pipeline_status() -> dict[str, Any]:
    """Return Medallion table counts, freshness, source registry, recent runs, and DQ checks."""
    sources = fetch_all("SELECT * FROM ops.source_registry ORDER BY source_id")
    runs = fetch_all(
        """
        SELECT run_id, job_name, source_name, started_at, finished_at,
               duration_seconds, status, rows_ingested, rows_rejected, error_message, metadata
        FROM ops.pipeline_runs
        ORDER BY started_at DESC
        LIMIT 30
        """
    )
    dq_checks = fetch_all(
        """
        SELECT DISTINCT ON (check_name)
            check_id, run_ts, layer, table_name, check_name, status,
            observed_value, threshold, details
        FROM ops.dq_checks
        ORDER BY check_name, run_ts DESC
        """
    )
    lineage = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM bronze.raw_cities) AS bronze_cities,
            (SELECT COUNT(*) FROM bronze.raw_stations) AS bronze_stations,
            (SELECT COUNT(*) FROM bronze.raw_aq_measurements) AS bronze_aq_rows,
            (SELECT COUNT(*) FROM bronze.raw_weather_hourly) AS bronze_weather_rows,
            (SELECT COUNT(*) FROM bronze.raw_cams_aq_hourly) AS bronze_cams_rows,
            (SELECT COUNT(*) FROM bronze.raw_nasa_power_daily) AS bronze_nasa_power_rows,
            (SELECT COUNT(*) FROM bronze.raw_env_events) AS bronze_env_events,
            (SELECT COUNT(*) FROM silver.int_city_hourly_clean) AS silver_city_hours,
            (SELECT COUNT(*) FROM gold.mart_city_daily) AS gold_city_days,
            (SELECT COUNT(*) FROM ml.anomaly_events WHERE is_anomaly) AS ml_anomalies,
            (SELECT COUNT(*) FROM ml.forecasts) AS ml_forecasts,
            (SELECT MAX(ts_utc) FROM bronze.raw_aq_measurements) AS latest_aq_utc,
            (SELECT MAX(ingested_at) FROM bronze.raw_weather_hourly) AS latest_weather_ingested
        """
    )
    stations = fetch_all(
        """
        SELECT location_id, station_name, city, agency, provider, readings,
               coverage, stuck_share, anomaly_share, reliability_score,
               is_usable, quality_note, last_reading
        FROM gold.mart_station_reliability
        ORDER BY reliability_score DESC
        LIMIT 100
        """
    )

    return {
        "lineage": lineage,
        "sources": sources,
        "runs": runs,
        "dq_checks": dq_checks,
        "stations": stations,
    }


@router.post("/trigger", dependencies=[Depends(require_admin_key)])
def trigger_pipeline_job(
    body: PipelineTriggerRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, str]:
    """Queue an operational pipeline task asynchronously (requires X-Admin-Key)."""
    if body.job == "dq-checks":
        background_tasks.add_task(run_quality_checks)
    elif body.job == "ingest-weather":
        background_tasks.add_task(ingest_weather_and_satellite)
    elif body.job == "ingest-events":
        background_tasks.add_task(ingest_environmental_events)
    elif body.job == "predict-ml":
        from airwatch.ml.forecast import generate_forecasts
        from airwatch.ml.risk import update_city_regimes_and_alerts

        background_tasks.add_task(generate_forecasts)
        background_tasks.add_task(update_city_regimes_and_alerts)
    elif body.job == "briefing":
        from airwatch.ai.reports import generate_daily_briefing

        background_tasks.add_task(generate_daily_briefing)

    return {"status": "queued", "job": body.job}
