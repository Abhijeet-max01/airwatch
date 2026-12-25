"""Prefect 3 workflows orchestrating AirWatch Bronze ingestion, dbt, ML, and DQ checks."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from airwatch.config import DBT_PROJECT_DIR, get_settings
from airwatch.logging_utils import setup_logging, track_pipeline_run
from airwatch.pipelines.ingest_aq import ingest_air_quality
from airwatch.pipelines.ingest_events import ingest_environmental_events
from airwatch.pipelines.ingest_weather import ingest_weather_and_satellite
from airwatch.pipelines.init_db import init_database
from airwatch.pipelines.stations import sync_stations
from airwatch.quality.checks import run_quality_checks
from prefect import flow, task

logger = setup_logging("airwatch.prefect")


@task(name="ensure-database-schema", retries=1)
def task_init_db() -> None:
    init_database()


@task(name="sync-openaq-stations", retries=2, retry_delay_seconds=30)
def task_sync_stations() -> dict[str, int]:
    return sync_stations()


@task(name="ingest-openaq-hourly", retries=2, retry_delay_seconds=30)
def task_ingest_aq(backfill_days: int | None = None) -> dict[str, int]:
    return ingest_air_quality(backfill_days_override=backfill_days)


@task(name="ingest-weather-satellite", retries=2, retry_delay_seconds=20)
def task_ingest_weather(backfill_days: int | None = None) -> dict[str, int]:
    return ingest_weather_and_satellite(backfill_days_override=backfill_days)


@task(name="ingest-nasa-eonet-events", retries=2, retry_delay_seconds=20)
def task_ingest_events() -> int:
    return ingest_environmental_events()


@task(name="detect-sensor-anomalies")
def task_detect_anomalies() -> dict[str, Any]:
    from airwatch.ml.anomaly import run_anomaly_detection

    return run_anomaly_detection()


@task(name="run-dbt-build")
def task_run_dbt(command: str = "build") -> int:
    return run_dbt_command([command])


@task(name="run-ml-predict")
def task_ml_predict() -> dict[str, Any]:
    from airwatch.ml.forecast import generate_forecasts
    from airwatch.ml.risk import update_city_regimes_and_alerts

    fc = generate_forecasts()
    rg = update_city_regimes_and_alerts()
    return {"forecasts": fc, "regimes": rg}


@task(name="run-ml-train")
def task_ml_train() -> dict[str, Any]:
    from airwatch.ml.forecast import train_and_evaluate_forecasters
    from airwatch.ml.risk import train_risk_classifier

    fc_metrics = train_and_evaluate_forecasters()
    risk_metrics = train_risk_classifier()
    return {"forecast_models": fc_metrics, "risk_model": risk_metrics}


@task(name="run-quality-checks")
def task_dq_checks() -> list[dict[str, Any]]:
    return run_quality_checks()


@task(name="generate-daily-ai-briefing")
def task_daily_briefing() -> str:
    from airwatch.ai.reports import generate_daily_briefing

    report = generate_daily_briefing()
    return report["report_id"]


def run_dbt_command(args: list[str]) -> int:
    """Execute dbt against `warehouse_dbt` with env vars derived from DATABASE_URL."""
    settings = get_settings()
    env = os.environ.copy()
    env.update(settings.dbt_env_vars())

    dbt_bin = str(Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt"))
    if not Path(dbt_bin).exists():
        dbt_bin = "dbt"

    with track_pipeline_run(f"dbt_{args[0]}", source_name="warehouse_dbt") as tracker:
        cmd = [
            dbt_bin,
            *args,
            "--project-dir",
            str(DBT_PROJECT_DIR),
            "--profiles-dir",
            str(DBT_PROJECT_DIR),
        ]
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
        logger.info("dbt stdout:\n%s", proc.stdout[-2000:])
        if proc.returncode != 0:
            logger.error("dbt stderr:\n%s", proc.stderr[-2000:])
            raise RuntimeError(f"dbt {' '.join(args)} failed with exit code {proc.returncode}")
        tracker.add_metric("dbt_exit_code", proc.returncode)
        return proc.returncode


@flow(name="airwatch-hourly-pipeline")
def hourly_pipeline_flow(backfill_days: int | None = None) -> dict[str, Any]:
    """Hourly orchestration: ingest Bronze -> anomaly detection -> dbt Silver/Gold -> ML predict -> DQ."""
    task_init_db()
    aq_res = task_ingest_aq(backfill_days=backfill_days)
    w_res = task_ingest_weather(backfill_days=backfill_days)
    anom_res = task_detect_anomalies()
    dbt_rc = task_run_dbt("build")
    ml_res = task_ml_predict()
    dq_res = task_dq_checks()
    return {
        "aq": aq_res,
        "weather": w_res,
        "anomalies": anom_res,
        "dbt_exit_code": dbt_rc,
        "ml": ml_res,
        "dq_checks": len(dq_res),
    }


@flow(name="airwatch-daily-pipeline")
def daily_pipeline_flow() -> dict[str, Any]:
    """Daily orchestration: station discovery, EONET events, dbt build, ML retraining, AI briefing."""
    task_init_db()
    st_res = task_sync_stations()
    try:
        ev_count = task_ingest_events()
    except Exception as exc:
        logger.warning("NASA EONET unavailable today, continuing daily pipeline: %s", exc)
        ev_count = 0
    w_res = task_ingest_weather()
    dbt_rc = task_run_dbt("build")
    train_res = task_ml_train()
    pred_res = task_ml_predict()
    brief_id = task_daily_briefing()
    dq_res = task_dq_checks()
    return {
        "stations": st_res,
        "events": ev_count,
        "weather": w_res,
        "dbt_exit_code": dbt_rc,
        "training": train_res,
        "predictions": pred_res,
        "briefing_id": brief_id,
        "dq_checks": len(dq_res),
    }
