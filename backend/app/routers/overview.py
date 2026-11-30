"""Command Center overview endpoints."""

from __future__ import annotations

from typing import Any

from airwatch.db import fetch_all, fetch_one
from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/overview", tags=["overview"])


@router.get("")
def get_overview() -> dict[str, Any]:
    """Return national command-center KPIs, city leaderboard, latest readings, and active alerts."""
    leaderboard = fetch_all(
        """
        SELECT city, state, region, population_millions, avg_pm25, peak_pm25,
               avg_aqi, dominant_aqi_category, days_tracked, days_above_naaqs,
               days_above_who, pct_days_above_naaqs, population_exposure_index,
               usable_stations, total_stations, avg_station_reliability, pollution_rank
        FROM gold.mart_city_leaderboard
        ORDER BY pollution_rank ASC
        """
    )

    latest_readings = fetch_all(
        """
        SELECT DISTINCT ON (city)
            city, state, region, lat, lon, ts_ist, pm25, pm10, no2, o3,
            aqi_value, dominant_pollutant, aqi_category,
            temperature_c, humidity_pct, wind_speed_ms, boundary_layer_height_m,
            cams_pm25, stations_reporting
        FROM gold.mart_city_hourly
        WHERE pm25 IS NOT NULL
        ORDER BY city, ts_utc DESC
        """
    )

    alerts = fetch_all(
        """
        SELECT alert_id, city, alert_type, severity, metric_name, metric_value,
               threshold_value, title, explanation, created_at
        FROM ops.alerts
        WHERE is_active = TRUE
        ORDER BY
            CASE severity WHEN 'critical' THEN 1 WHEN 'warning' THEN 2 ELSE 3 END,
            created_at DESC
        LIMIT 12
        """
    )

    latest_briefing = fetch_one(
        """
        SELECT report_id, title, summary_markdown, provider, created_at
        FROM app.ai_reports
        ORDER BY created_at DESC
        LIMIT 1
        """
    )

    freshness = fetch_one(
        """
        SELECT
            MAX(ts_utc) AS latest_aq_utc,
            COUNT(*) AS total_hourly_rows,
            COUNT(DISTINCT city) AS cities_active
        FROM gold.mart_city_hourly
        """
    )

    return {
        "kpis": {
            "cities_monitored": len(leaderboard) or len(latest_readings),
            "active_alerts": len(alerts),
            "cities_above_naaqs_now": sum(
                1 for r in latest_readings if (r.get("pm25") or 0) > 60.0
            ),
            "national_avg_pm25": (
                round(
                    sum(float(r["pm25"]) for r in latest_readings) / len(latest_readings),
                    1,
                )
                if latest_readings
                else None
            ),
            "latest_aq_utc": freshness["latest_aq_utc"] if freshness else None,
            "total_hourly_rows": freshness["total_hourly_rows"] if freshness else 0,
        },
        "leaderboard": leaderboard,
        "latest_readings": latest_readings,
        "alerts": alerts,
        "latest_briefing": latest_briefing,
    }
