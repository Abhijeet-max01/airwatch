"""Runtime Data Quality & Freshness Checks persisted to `ops.dq_checks`."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from airwatch.config import get_pipeline_config
from airwatch.db import fetch_one, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run

logger = setup_logging("airwatch.quality.checks")


def run_quality_checks() -> list[dict[str, Any]]:
    """Evaluate freshness, completeness, sensor health, and cross-source checks."""
    cfg = get_pipeline_config()["quality"]
    freshness_sla_h = int(cfg["freshness_sla_hours"])
    results: list[dict[str, Any]] = []

    with track_pipeline_run("data_quality_checks", source_name="warehouse") as tracker:
        checks_spec = [
            (
                "bronze",
                "bronze.raw_aq_measurements",
                "aq_freshness_sla",
                """
                SELECT EXTRACT(EPOCH FROM (NOW() - MAX(ts_utc))) / 3600.0 AS age_hours
                FROM bronze.raw_aq_measurements
                """,
                lambda row: (
                    "pass"
                    if row and row["age_hours"] is not None and row["age_hours"] <= freshness_sla_h
                    else "warn"
                ),
                lambda row: f"{row['age_hours']:.1f}h" if row and row["age_hours"] is not None else "empty",
                f"<= {freshness_sla_h}h",
                "Hours since latest ground AQ reading in Bronze.",
            ),
            (
                "bronze",
                "bronze.raw_weather_hourly",
                "weather_freshness_sla",
                """
                SELECT EXTRACT(EPOCH FROM (NOW() - MAX(ts_utc))) / 3600.0 AS age_hours
                FROM bronze.raw_weather_hourly
                WHERE is_forecast = FALSE
                """,
                lambda row: (
                    "pass"
                    if row and row["age_hours"] is not None and row["age_hours"] <= freshness_sla_h
                    else "warn"
                ),
                lambda row: f"{row['age_hours']:.1f}h" if row and row["age_hours"] is not None else "empty",
                f"<= {freshness_sla_h}h",
                "Hours since latest observed hourly meteorology record in Bronze.",
            ),
            (
                "bronze",
                "bronze.raw_aq_measurements",
                "no_negative_pm25",
                """
                SELECT COUNT(*) AS bad_count
                FROM bronze.raw_aq_measurements
                WHERE parameter = 'pm25' AND value < 0
                """,
                lambda row: "pass" if row and row["bad_count"] == 0 else "fail",
                lambda row: str(row["bad_count"]) if row else "0",
                "0 rows",
                "Negative PM2.5 readings detected in Bronze.",
            ),
            (
                "silver",
                "silver.int_station_quality",
                "usable_station_ratio",
                """
                SELECT
                    COUNT(*) FILTER (WHERE is_usable) AS usable,
                    COUNT(*) AS total
                FROM silver.int_station_quality
                """,
                lambda row: (
                    "pass"
                    if row and row["total"] > 0 and (row["usable"] / row["total"]) >= 0.5
                    else "warn"
                ),
                lambda row: (
                    f"{row['usable']}/{row['total']}" if row and row["total"] else "0/0"
                ),
                ">= 50% stations usable",
                "Share of monitored stations passing frozen-sensor and coverage SLAs.",
            ),
            (
                "gold",
                "gold.mart_city_daily",
                "gold_daily_completeness",
                """
                SELECT COUNT(DISTINCT city) AS cities
                FROM gold.mart_city_daily
                WHERE reading_date >= (NOW() AT TIME ZONE 'Asia/Kolkata')::date - 2
                """,
                lambda row: "pass" if row and row["cities"] >= 5 else "warn",
                lambda row: f"{row['cities']} cities" if row else "0 cities",
                ">= 5 cities in last 48h",
                "Active cities producing complete daily Gold aggregates.",
            ),
        ]

        for layer, table_name, check_name, sql, eval_fn, obs_fn, threshold, details in checks_spec:
            try:
                row = fetch_one(sql)
                status = eval_fn(row)
                observed = obs_fn(row)
            except Exception as exc:
                status = "fail"
                observed = "error"
                details = f"{details} (query error: {exc})"
            results.append(
                {
                    "run_ts": datetime.now(timezone.utc),
                    "layer": layer,
                    "table_name": table_name,
                    "check_name": check_name,
                    "status": status,
                    "observed_value": observed,
                    "threshold": threshold,
                    "details": details,
                }
            )

        with get_conn() as conn:
            with conn.cursor() as cur:
                for item in results:
                    cur.execute(
                        """
                        INSERT INTO ops.dq_checks
                            (run_ts, layer, table_name, check_name, status, observed_value, threshold, details)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            item["run_ts"],
                            item["layer"],
                            item["table_name"],
                            item["check_name"],
                            item["status"],
                            item["observed_value"],
                            item["threshold"],
                            item["details"],
                        ),
                    )
            conn.commit()

        failed = sum(1 for r in results if r["status"] == "fail")
        warned = sum(1 for r in results if r["status"] == "warn")
        tracker.add_metric("checks_total", len(results))
        tracker.add_metric("checks_failed", failed)
        tracker.add_metric("checks_warned", warned)

    return results
