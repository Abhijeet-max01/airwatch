"""Personal Environmental Exposure & Outdoor Activity Planner API."""

from __future__ import annotations

from typing import Any, Literal

from airwatch.db import fetch_all, fetch_one
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/v1/planner", tags=["activity-planner"])

ACTIVITY_WEIGHTS: dict[str, dict[str, Any]] = {
    "walking": {"label": "Walking", "exertion": "Light", "pm_sensitivity": 1.0},
    "running": {"label": "Running / Jogging", "exertion": "High breathing rate", "pm_sensitivity": 1.35},
    "cycling": {"label": "Cycling", "exertion": "Moderate-High", "pm_sensitivity": 1.25},
    "outdoor_sports": {"label": "Outdoor Sports", "exertion": "High", "pm_sensitivity": 1.3},
    "travelling": {"label": "Commuting / Travelling", "exertion": "Low-Moderate", "pm_sensitivity": 0.9},
    "outdoor_work": {"label": "Outdoor Work", "exertion": "Prolonged exposure", "pm_sensitivity": 1.2},
}


def _score_window(
    est_pm25: float,
    temp_c: float | None,
    rain_prob: float | None,
    uv: float | None,
    sensitivity: float,
) -> tuple[str, list[str], float]:
    """Compute an interpretable suitability tier and plain-language precautions."""
    effective_pm = est_pm25 * sensitivity
    concerns: list[str] = []

    if effective_pm > 120:
        concerns.append(f"High fine-particle burden (~{est_pm25:.0f} µg/m³ PM2.5)")
    elif effective_pm > 60:
        concerns.append(f"Above India 24h standard (~{est_pm25:.0f} µg/m³ PM2.5)")

    if temp_c is not None and temp_c >= 36:
        concerns.append(f"High heat stress ({temp_c:.1f}°C)")
    elif temp_c is not None and temp_c <= 8:
        concerns.append(f"Cold morning/night air ({temp_c:.1f}°C)")

    if rain_prob is not None and rain_prob >= 55:
        concerns.append(f"Likely rainfall ({rain_prob:.0f}% chance)")

    if uv is not None and uv >= 7:
        concerns.append(f"High UV exposure (UV {uv:.1f})")

    score = effective_pm + (25 if (rain_prob or 0) >= 60 else 0) + (20 if (temp_c or 22) >= 38 else 0)
    if effective_pm <= 45 and not concerns:
        tier = "Favourable"
    elif effective_pm <= 85:
        tier = "Moderate — Pace & Monitor"
    elif effective_pm <= 140:
        tier = "Caution — Prefer Indoor Alternative"
    else:
        tier = "Unfavourable — Avoid Prolonged Exertion"

    return tier, concerns, round(score, 1)


@router.get("")
def plan_outdoor_activity(
    city: str = Query(default="Delhi"),
    activity: Literal[
        "walking",
        "running",
        "cycling",
        "outdoor_sports",
        "travelling",
        "outdoor_work",
    ] = Query(default="running"),
) -> dict[str, Any]:
    """Estimate upcoming 48h suitability windows combining weather forecasts, diurnal patterns, and ML forecasts."""
    meta = fetch_one("SELECT * FROM bronze.raw_cities WHERE LOWER(city) = LOWER(%s)", (city,))
    if not meta:
        raise HTTPException(status_code=404, detail=f"City '{city}' not found.")
    canonical = meta["city"]

    act_info = ACTIVITY_WEIGHTS[activity]

    latest_obs = fetch_one(
        """
        SELECT ts_ist, pm25, pm10, aqi_value, aqi_category, is_official_naqi,
               temperature_c, apparent_temperature_c, humidity_pct, wind_speed_ms, uv_index
        FROM gold.mart_city_hourly
        WHERE city = %s AND pm25 IS NOT NULL
        ORDER BY ts_utc DESC
        LIMIT 1
        """,
        (canonical,),
    )

    diurnal = fetch_all(
        """
        SELECT hour_of_day, avg_pm25, cleanest_rank
        FROM gold.mart_city_diurnal_profile
        WHERE city = %s
        ORDER BY hour_of_day ASC
        """,
        (canonical,),
    )
    diurnal_map = {int(d["hour_of_day"]): float(d["avg_pm25"]) for d in diurnal}
    overall_diurnal_mean = (
        sum(diurnal_map.values()) / len(diurnal_map)
        if diurnal_map
        else (float(latest_obs["pm25"]) if latest_obs else 50.0)
    )

    forecasts = fetch_all(
        """
        SELECT DISTINCT ON (horizon_hours)
            horizon_hours, predicted_pm25, lower_ci_pm25, upper_ci_pm25, risk_level
        FROM ml.forecasts
        WHERE city = %s
        ORDER BY horizon_hours ASC, issued_at DESC
        """,
        (canonical,),
    )
    fc_24 = next((float(f["predicted_pm25"]) for f in forecasts if f["horizon_hours"] == 24), None)

    weather_fc = fetch_all(
        """
        SELECT f.ts_ist, f.ts_utc, f.temperature_c, f.apparent_temperature_c,
               f.humidity_pct, f.precipitation_prob_pct, f.precipitation_mm,
               f.wind_speed_ms, f.uv_index, f.boundary_layer_height_m,
               c.pm25_ugm3 AS cams_pm25
        FROM silver.stg_weather_forecast f
        LEFT JOIN bronze.raw_cams_aq_hourly c
          ON c.city = f.city AND c.ts_utc = f.ts_utc AND c.is_forecast = TRUE
        WHERE f.city = %s
        ORDER BY f.ts_utc ASC
        LIMIT 48
        """,
        (canonical,),
    )

    base_pm = fc_24 or (float(latest_obs["pm25"]) if latest_obs else overall_diurnal_mean)
    windows: list[dict[str, Any]] = []

    for w in weather_fc:
        hr = w["ts_ist"].hour
        diurnal_factor = (
            (diurnal_map[hr] / overall_diurnal_mean)
            if (hr in diurnal_map and overall_diurnal_mean > 0)
            else 1.0
        )
        # Blend ML city baseline adjusted by typical diurnal ratio + CAMS forecast if available
        est_pm = base_pm * diurnal_factor
        if w.get("cams_pm25") is not None:
            est_pm = 0.65 * est_pm + 0.35 * float(w["cams_pm25"])
        est_pm = round(max(1.0, est_pm), 1)

        tier, concerns, score = _score_window(
            est_pm,
            w.get("apparent_temperature_c") or w.get("temperature_c"),
            w.get("precipitation_prob_pct"),
            w.get("uv_index"),
            float(act_info["pm_sensitivity"]),
        )
        windows.append(
            {
                "ts_ist": w["ts_ist"],
                "hour_ist": hr,
                "estimated_pm25": est_pm,
                "temperature_c": w.get("temperature_c"),
                "feels_like_c": w.get("apparent_temperature_c"),
                "rain_prob_pct": w.get("precipitation_prob_pct"),
                "wind_speed_ms": w.get("wind_speed_ms"),
                "uv_index": w.get("uv_index"),
                "suitability": tier,
                "concerns": concerns,
                "burden_score": score,
            }
        )

    best_windows = sorted(
        [w for w in windows if 5 <= w["hour_ist"] <= 21],
        key=lambda x: x["burden_score"],
    )[:4]

    nearby_comparison = fetch_all(
        """
        SELECT city, avg_pm25, dominant_aqi_category
        FROM gold.mart_city_leaderboard
        ORDER BY avg_pm25 ASC
        LIMIT 5
        """
    )

    return {
        "city": canonical,
        "activity": act_info["label"],
        "exertion_profile": act_info["exertion"],
        "current_conditions": latest_obs,
        "best_daytime_windows": best_windows,
        "hourly_outlook": windows[:24],
        "cleaner_reference_cities": nearby_comparison,
        "precautions": [
            "Check latest station readings before heading out, especially near busy roads.",
            "For high-exertion workouts during Moderate/Poor conditions, shorten duration or move indoors.",
            "Sensitive groups (children, elderly, respiratory/cardiac conditions) should follow conservative limits.",
        ],
        "disclaimer": (
            "City-level environmental guidance derived from nearest active ground stations, historical hourly patterns, "
            "and regional weather/CAMS forecasts. It does not measure hyperlocal street-level traffic fumes and is not medical advice."
        ),
    }
