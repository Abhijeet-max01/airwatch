"""Strict AST-validated Natural-Language-to-SQL engine over Gold/Silver/ML/Ops schemas."""

from __future__ import annotations

import re
from typing import Any

import sqlglot
from airwatch.db import execute_readonly_query
from sqlglot import exp

ALLOWED_SCHEMAS = {"gold", "silver", "ml", "ops"}
FORBIDDEN_FUNCTIONS = {
    "pg_sleep",
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "lo_import",
    "lo_export",
    "dblink",
    "dblink_exec",
    "copy",
    "query_to_xml",
}

ANALYTICS_SCHEMA_PROMPT = """
Available read-only PostgreSQL tables (ONLY query these schemas):
1. gold.mart_city_hourly (city, state, region, ts_utc, ts_ist, pm25, pm10, no2, o3, aqi_value, dominant_pollutant, aqi_category, temperature_c, humidity_pct, wind_speed_ms, wind_direction_deg, pressure_msl_hpa, precipitation_mm, boundary_layer_height_m, cams_pm25, cams_dust)
2. gold.mart_city_daily (city, state, region, reading_date, avg_pm25, peak_pm25, avg_pm10, avg_no2, avg_o3, avg_temp_c, avg_humidity_pct, avg_wind_speed_ms, avg_pblh_m, total_precip_mm, avg_cams_pm25, solar_radiation_kwh_m2, hours_reporting, is_complete_day, aqi_value, aqi_category, above_naaqs, above_who)
3. gold.mart_city_leaderboard (city, state, region, avg_pm25, peak_pm25, avg_aqi, dominant_aqi_category, days_tracked, days_above_naaqs, days_above_who, pct_days_above_naaqs, population_exposure_index, usable_stations, total_stations, avg_station_reliability, pollution_rank)
4. gold.mart_city_diurnal_profile (city, hour_of_day, avg_pm25, avg_pblh_m, avg_wind_speed_ms, samples, cleanest_rank)
5. gold.mart_weather_pollution (city, ts_ist, reading_date, pm25, wind_speed_ms, humidity_pct, boundary_layer_height_m, dispersion_regime, wind_band)
6. gold.mart_satellite_vs_ground (city, ts_ist, reading_date, ground_pm25, satellite_cams_pm25, ground_minus_cams_pm25, abs_error_pm25, cams_dust, alignment_status)
7. gold.mart_spatial_events_impact (event_id, title, category, status, event_date_ist, city, distance_km, city_pm25_event_day, city_pm25_next_day, next_day_pm25_delta)
8. gold.mart_station_reliability (location_id, station_name, city, agency, readings, stuck_share, anomaly_share, coverage, is_usable, reliability_score, quality_note)
9. ml.forecasts (city, issued_at, target_ts_utc, horizon_hours, model_name, predicted_pm25, lower_ci_pm25, upper_ci_pm25, predicted_aqi, predicted_category, spike_risk_prob, risk_level)
10. ml.model_runs (model_name, task_type, horizon_hours, rmse, mae, r2, baseline_rmse, is_champion, created_at)
11. ml.city_regimes (city, cluster_id, regime_label, avg_pm25, avg_wind_ms, avg_pblh_m, naaqs_exceedance_pct, summary)
12. ml.anomaly_events (location_id, sensor_id, parameter, ts_utc, value, rolling_median, robust_z, is_anomaly, anomaly_reason)
13. ops.pipeline_runs (job_name, source_name, started_at, duration_seconds, status, rows_ingested, rows_rejected)
14. ops.alerts (city, alert_type, severity, title, explanation, is_active, created_at)
"""


class UnsafeSQLError(ValueError):
    """Raised when generated or supplied SQL violates read-only safety constraints."""


def validate_safe_sql(raw_sql: str, max_limit: int = 100) -> str:
    """Validate SQL via sqlglot AST: single SELECT, allowlisted schemas, bounded LIMIT."""
    cleaned = raw_sql.strip()
    # Strip markdown code fences if an LLM wrapped the SQL
    cleaned = re.sub(r"^```(?:sql)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.strip().rstrip(";")

    if not cleaned:
        raise UnsafeSQLError("Empty SQL query.")
    if "--" in cleaned or "/*" in cleaned:
        raise UnsafeSQLError("SQL comments are not allowed.")

    try:
        parsed = sqlglot.parse(cleaned, read="postgres")
    except Exception as exc:
        raise UnsafeSQLError(f"Invalid SQL syntax: {exc}") from exc

    if len(parsed) != 1:
        raise UnsafeSQLError("Only a single SQL statement is permitted.")

    stmt = parsed[0]
    if not isinstance(stmt, exp.Select):
        raise UnsafeSQLError("Only SELECT statements are permitted.")

    # Reject mutations or unsafe expressions anywhere in AST
    disallowed_nodes = (
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Drop,
        exp.Alter,
        exp.Create,
        exp.Command,
    )
    for node in stmt.walk():
        if isinstance(node, disallowed_nodes):
            raise UnsafeSQLError(f"Disallowed SQL operation: {type(node).__name__}")
        if isinstance(node, exp.Anonymous) and node.name.lower() in FORBIDDEN_FUNCTIONS:
            raise UnsafeSQLError(f"Forbidden SQL function: {node.name}")
        if isinstance(node, exp.Func) and node.sql_name().lower() in FORBIDDEN_FUNCTIONS:
            raise UnsafeSQLError(f"Forbidden SQL function: {node.sql_name()}")

    # Collect CTE names so they are not flagged as missing schemas
    cte_names = {
        cte.alias_or_name.lower()
        for cte in stmt.find_all(exp.CTE)
        if cte.alias_or_name
    }

    for tbl in stmt.find_all(exp.Table):
        tbl_name = tbl.name.lower()
        schema_name = tbl.db.lower() if tbl.db else ""
        if not schema_name and tbl_name in cte_names:
            continue
        if schema_name not in ALLOWED_SCHEMAS:
            raise UnsafeSQLError(
                f"Schema '{schema_name or 'default'}' is not in allowed schemas {sorted(ALLOWED_SCHEMAS)}."
            )

    # Enforce LIMIT <= max_limit
    limit_expr = stmt.args.get("limit")
    if limit_expr is None:
        stmt = stmt.limit(max_limit)
    else:
        try:
            lim_val = int(limit_expr.expression.name)
            if lim_val > max_limit or lim_val <= 0:
                stmt = stmt.limit(max_limit)
        except Exception:
            stmt = stmt.limit(max_limit)

    return stmt.sql(dialect="postgres")


def run_validated_nl_sql(sql: str) -> dict[str, Any]:
    """Validate and execute SQL inside a read-only PostgreSQL transaction."""
    safe_sql = validate_safe_sql(sql)
    rows = execute_readonly_query(safe_sql, timeout_ms=5000, max_rows=100)
    return {
        "sql": safe_sql,
        "row_count": len(rows),
        "rows": rows,
    }
