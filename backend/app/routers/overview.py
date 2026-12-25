"""Command Center overview endpoints with plain-language environmental narrative & weather."""

from __future__ import annotations

from typing import Any

from airwatch.db import fetch_all, fetch_one
from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/overview", tags=["overview"])


@router.get("")
def get_overview() -> dict[str, Any]:
    """Return national command-center KPIs, live AQ + weather, leaderboard, alerts, events, and narrative."""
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
            aqi_value, dominant_pollutant, aqi_category, is_official_naqi, aqi_basis,
            temperature_c, apparent_temperature_c, humidity_pct,
            wind_speed_ms, wind_direction_deg, precipitation_mm,
            cloud_cover_pct, visibility_m, boundary_layer_height_m,
            ventilation_index, uv_index, cams_pm25, stations_reporting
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

    upcoming_risks = fetch_all(
        """
        SELECT DISTINCT ON (city)
            city, horizon_hours, target_ts_utc, predicted_pm25, lower_ci_pm25, upper_ci_pm25,
            predicted_aqi, predicted_category, spike_risk_prob, risk_level
        FROM ml.forecasts
        WHERE horizon_hours = 24 AND risk_level IN ('High', 'Moderate')
        ORDER BY city, issued_at DESC
        """
    )
    upcoming_risks.sort(key=lambda r: float(r.get("spike_risk_prob") or 0), reverse=True)

    recent_events = fetch_all(
        """
        SELECT DISTINCT ON (event_id)
            event_id, title, category, status, event_date_ist, city AS nearest_city,
            distance_km, next_day_pm25_delta
        FROM gold.mart_spatial_events_impact
        ORDER BY event_id, distance_km ASC
        LIMIT 6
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

    # Plain-language environmental synthesis strictly grounded in observed rows
    high_burden = [r for r in latest_readings if (r.get("pm25") or 0) > 90.0]
    calm_high = [
        r["city"]
        for r in high_burden
        if (r.get("wind_speed_ms") or 99) < 2.2 or (r.get("boundary_layer_height_m") or 9999) < 450
    ]
    cleanest = sorted(
        [r for r in latest_readings if r.get("pm25") is not None],
        key=lambda x: float(x["pm25"]),
    )

    if high_burden:
        top_names = ", ".join(r["city"] for r in sorted(high_burden, key=lambda x: float(x["pm25"]), reverse=True)[:3])
        narrative = (
            f"Elevated fine-particle pollution is currently observed in {len(high_burden)} monitored cities including {top_names}. "
            + (
                f"Low winds and a shallow atmospheric mixing layer in {', '.join(calm_high[:3])} may be contributing to pollutant accumulation near the surface. "
                if calm_high
                else ""
            )
            + (
                f"Meanwhile, {cleanest[0]['city']} ({cleanest[0]['pm25']} µg/m³) shows the cleanest recent conditions."
                if cleanest
                else ""
            )
        )
    elif latest_readings:
        narrative = (
            f"Across {len(latest_readings)} monitored cities, current fine-particle levels are largely within Good to Satisfactory ranges. "
            + (
                f"Cleanest reading: {cleanest[0]['city']} ({cleanest[0]['pm25']} µg/m³)."
                if cleanest
                else ""
            )
        )
    else:
        narrative = "Awaiting live observations from the monitoring network."

    avg_temp = (
        round(
            sum(float(r["temperature_c"]) for r in latest_readings if r.get("temperature_c") is not None)
            / max(sum(1 for r in latest_readings if r.get("temperature_c") is not None), 1),
            1,
        )
        if latest_readings
        else None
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
            "national_avg_temp_c": avg_temp,
            "latest_aq_utc": freshness["latest_aq_utc"] if freshness else None,
            "total_hourly_rows": freshness["total_hourly_rows"] if freshness else 0,
        },
        "narrative": narrative,
        "leaderboard": leaderboard,
        "latest_readings": latest_readings,
        "alerts": alerts,
        "upcoming_risks": upcoming_risks[:6],
        "recent_events": recent_events,
        "latest_briefing": latest_briefing,
    }
