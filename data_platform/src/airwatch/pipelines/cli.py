"""Unified CLI entrypoint for AirWatch data engineering, ML, and AI jobs."""

from __future__ import annotations

import argparse
import json
import sys

from airwatch.logging_utils import setup_logging
from airwatch.pipelines.ingest_aq import ingest_air_quality
from airwatch.pipelines.ingest_events import ingest_environmental_events
from airwatch.pipelines.ingest_weather import ingest_weather_and_satellite
from airwatch.pipelines.init_db import init_database
from airwatch.pipelines.prefect_flows import (
    daily_pipeline_flow,
    hourly_pipeline_flow,
    run_dbt_command,
)
from airwatch.pipelines.stations import sync_cities, sync_stations
from airwatch.quality.checks import run_quality_checks


def main(argv: list[str] | None = None) -> int:
    setup_logging("airwatch.cli")
    parser = argparse.ArgumentParser(prog="airwatch", description="AirWatch Platform CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Initialize Medallion schemas and tables in PostgreSQL")
    sub.add_parser("sync-cities", help="Sync curated Indian cities and elevations")
    sub.add_parser("sync-stations", help="Discover and sync OpenAQ stations in India")

    p_aq = sub.add_parser("ingest-aq", help="Ingest OpenAQ multi-pollutant readings")
    p_aq.add_argument("--backfill-days", type=int, default=None)

    p_w = sub.add_parser("ingest-weather", help="Ingest Open-Meteo weather, CAMS AQ & NASA POWER")
    p_w.add_argument("--backfill-days", type=int, default=None)

    sub.add_parser("ingest-events", help="Ingest NASA EONET wildfire and dust events")
    sub.add_parser("detect-anomalies", help="Run incremental multi-detector anomaly detection")

    p_dbt = sub.add_parser("dbt", help="Run dbt command (build, run, test, compile)")
    p_dbt.add_argument("dbt_args", nargs=argparse.REMAINDER)

    sub.add_parser("train-ml", help="Train and evaluate ML forecasting & risk models")
    sub.add_parser("predict-ml", help="Generate 24h/48h forecasts, regimes, and alerts")
    sub.add_parser("dq-checks", help="Run runtime data quality & freshness checks")
    sub.add_parser("briefing", help="Generate AI daily environmental briefing")

    p_hourly = sub.add_parser("run-hourly", help="Execute full Prefect hourly pipeline flow")
    p_hourly.add_argument("--backfill-days", type=int, default=None)

    sub.add_parser("run-daily", help="Execute full Prefect daily pipeline flow")

    args = parser.parse_args(argv)

    if args.command == "init-db":
        init_database()
        return 0
    if args.command == "sync-cities":
        print(json.dumps({"cities_synced": sync_cities()}))
        return 0
    if args.command == "sync-stations":
        print(json.dumps(sync_stations()))
        return 0
    if args.command == "ingest-aq":
        print(json.dumps(ingest_air_quality(backfill_days_override=args.backfill_days)))
        return 0
    if args.command == "ingest-weather":
        print(json.dumps(ingest_weather_and_satellite(backfill_days_override=args.backfill_days)))
        return 0
    if args.command == "ingest-events":
        print(json.dumps({"events": ingest_environmental_events()}))
        return 0
    if args.command == "detect-anomalies":
        from airwatch.ml.anomaly import run_anomaly_detection

        print(json.dumps(run_anomaly_detection(), default=str))
        return 0
    if args.command == "dbt":
        dbt_args = args.dbt_args or ["build"]
        return run_dbt_command(dbt_args)
    if args.command == "train-ml":
        from airwatch.ml.forecast import train_and_evaluate_forecasters
        from airwatch.ml.risk import train_risk_classifier

        print(
            json.dumps(
                {
                    "forecasters": train_and_evaluate_forecasters(),
                    "risk": train_risk_classifier(),
                },
                default=str,
            )
        )
        return 0
    if args.command == "predict-ml":
        from airwatch.ml.forecast import generate_forecasts
        from airwatch.ml.risk import update_city_regimes_and_alerts

        print(
            json.dumps(
                {
                    "forecasts": generate_forecasts(),
                    "regimes": update_city_regimes_and_alerts(),
                },
                default=str,
            )
        )
        return 0
    if args.command == "dq-checks":
        print(json.dumps(run_quality_checks(), default=str))
        return 0
    if args.command == "briefing":
        from airwatch.ai.reports import generate_daily_briefing

        print(json.dumps(generate_daily_briefing(), default=str))
        return 0
    if args.command == "run-hourly":
        print(json.dumps(hourly_pipeline_flow(backfill_days=args.backfill_days), default=str))
        return 0
    if args.command == "run-daily":
        print(json.dumps(daily_pipeline_flow(), default=str))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
