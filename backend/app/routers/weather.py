"""First-class Weather Intelligence API endpoints (observations, 7d forecasts, weather-pollution links)."""

from __future__ import annotations

import math
from typing import Any

from airwatch.db import fetch_all, fetch_one
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/v1/weather", tags=["weather-intelligence"])


def _wind_cardinal(deg: float | None) -> str:
    if deg is None:
        return "—"
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[round(float(deg) / 45.0) % 8]


def _weather_code_label(code: int | None) -> str:
    if code is None:
        return "Observed conditions"
    if code == 0:
        return "Clear sky"
    if code in (1, 2, 3):
        return "Partly cloudy"
    if code in (45, 48):
        return "Fog / Mist"
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return "Rain / Showers"
    if code in (95, 96, 99):
        return "Thunderstorm"
    return "Cloudy / Mixed"


def _corr(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 5:
        return None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0 or dy == 0:
        return None
    return round(num / (dx * dy), 3)


@router.get("")
def get_national_weather() -> dict[str, Any]:
    """Return latest observed meteorology and dispersion conditions across all monitored cities."""
    rows = fetch_all(
        """
        SELECT DISTINCT ON (w.city)
            w.city, c.state, c.region, c.lat, c.lon,
            w.ts_ist, w.source, w.temperature_c, w.apparent_temperature_c,
            w.humidity_pct, w.precipitation_prob_pct, w.wind_speed_ms,
            w.wind_direction_deg, w.pressure_msl_hpa, w.precipitation_mm,
            w.cloud_cover_pct, w.visibility_m, w.boundary_layer_height_m,
            w.uv_index, w.weather_code,
            h.pm25, h.aqi_value, h.aqi_category
        FROM silver.stg_weather_hourly w
        JOIN bronze.raw_cities c ON c.city = w.city
        LEFT JOIN gold.mart_city_hourly h ON h.city = w.city AND h.ts_utc = w.ts_utc
        ORDER BY w.city, w.ts_utc DESC
        """
    )

    for r in rows:
        r["wind_cardinal"] = _wind_cardinal(r.get("wind_direction_deg"))
        r["weather_label"] = _weather_code_label(r.get("weather_code"))
        r["visibility_km"] = (
            round(float(r["visibility_m"]) / 1000.0, 1) if r.get("visibility_m") is not None else None
        )

    low_wind_cities = [r["city"] for r in rows if (r.get("wind_speed_ms") or 99) < 2.0]
    rain_cities = [r["city"] for r in rows if (r.get("precipitation_mm") or 0) > 0.2]
    avg_temp = (
        round(sum(float(r["temperature_c"]) for r in rows if r.get("temperature_c") is not None) / max(len(rows), 1), 1)
        if rows
        else None
    )
    avg_wind = (
        round(sum(float(r["wind_speed_ms"]) for r in rows if r.get("wind_speed_ms") is not None) / max(len(rows), 1), 1)
        if rows
        else None
    )

    return {
        "summary": {
            "cities_count": len(rows),
            "avg_temp_c": avg_temp,
            "avg_wind_ms": avg_wind,
            "low_wind_cities": low_wind_cities,
            "rain_cities": rain_cities,
            "narrative": (
                f"Across {len(rows)} monitored cities, average temperature is {avg_temp}°C "
                f"and mean wind speed is {avg_wind} m/s. "
                + (
                    f"{len(low_wind_cities)} cities ({', '.join(low_wind_cities[:4])}) currently have calm winds (<2 m/s), "
                    "which can slow pollutant dispersion."
                    if low_wind_cities
                    else "Moderate winds are supporting surface mixing across most regions."
                )
            ),
        },
        "cities": rows,
    }


@router.get("/{city}")
def get_city_weather(
    city: str,
    days: int = Query(default=30, ge=7, le=90),
) -> dict[str, Any]:
    """Return current conditions, 7-day forecast, hourly timeline, and weather-pollution insights."""
    meta = fetch_one(
        "SELECT * FROM bronze.raw_cities WHERE LOWER(city) = LOWER(%s)",
        (city,),
    )
    if not meta:
        raise HTTPException(status_code=404, detail=f"City '{city}' not found.")
    canonical = meta["city"]

    current = fetch_one(
        """
        SELECT w.*, h.pm25, h.pm10, h.aqi_value, h.aqi_category, h.is_official_naqi
        FROM silver.stg_weather_hourly w
        LEFT JOIN gold.mart_city_hourly h ON h.city = w.city AND h.ts_utc = w.ts_utc
        WHERE w.city = %s
        ORDER BY w.ts_utc DESC
        LIMIT 1
        """,
        (canonical,),
    )
    if current:
        current["wind_cardinal"] = _wind_cardinal(current.get("wind_direction_deg"))
        current["weather_label"] = _weather_code_label(current.get("weather_code"))
        current["visibility_km"] = (
            round(float(current["visibility_m"]) / 1000.0, 1)
            if current.get("visibility_m") is not None
            else None
        )

    hourly_forecast = fetch_all(
        """
        SELECT f.ts_ist, f.ts_utc, f.temperature_c, f.apparent_temperature_c,
               f.humidity_pct, f.precipitation_prob_pct, f.precipitation_mm,
               f.cloud_cover_pct, f.visibility_m, f.wind_speed_ms,
               f.wind_direction_deg, f.pressure_msl_hpa, f.boundary_layer_height_m,
               f.uv_index, f.weather_code,
               c.pm25_ugm3 AS cams_pm25, c.dust_ugm3 AS cams_dust
        FROM silver.stg_weather_forecast f
        LEFT JOIN bronze.raw_cams_aq_hourly c
          ON c.city = f.city AND c.ts_utc = f.ts_utc AND c.is_forecast = TRUE
        WHERE f.city = %s
        ORDER BY f.ts_utc ASC
        LIMIT 168
        """,
        (canonical,),
    )
    for r in hourly_forecast:
        r["wind_cardinal"] = _wind_cardinal(r.get("wind_direction_deg"))
        r["weather_label"] = _weather_code_label(r.get("weather_code"))

    daily_forecast = fetch_all(
        """
        SELECT
            ts_ist::date AS forecast_date,
            ROUND(MIN(temperature_c)::numeric, 1) AS temp_min_c,
            ROUND(MAX(temperature_c)::numeric, 1) AS temp_max_c,
            ROUND(MAX(apparent_temperature_c)::numeric, 1) AS feels_like_max_c,
            ROUND(AVG(humidity_pct)::numeric, 0) AS avg_humidity_pct,
            ROUND(MAX(precipitation_prob_pct)::numeric, 0) AS max_rain_prob_pct,
            ROUND(SUM(COALESCE(precipitation_mm, 0))::numeric, 1) AS total_precip_mm,
            ROUND(AVG(wind_speed_ms)::numeric, 1) AS avg_wind_ms,
            ROUND(AVG(boundary_layer_height_m)::numeric, 0) AS avg_pblh_m,
            ROUND(MAX(uv_index)::numeric, 1) AS max_uv_index
        FROM silver.stg_weather_forecast
        WHERE city = %s
        GROUP BY ts_ist::date
        ORDER BY forecast_date ASC
        LIMIT 7
        """,
        (canonical,),
    )

    history_daily = fetch_all(
        """
        SELECT reading_date, avg_temp_c, avg_feels_like_c, avg_humidity_pct,
               avg_wind_speed_ms, avg_pblh_m, total_precip_mm,
               avg_cloud_cover_pct, avg_visibility_m, max_uv_index,
               avg_pm25, avg_pm10
        FROM gold.mart_city_daily
        WHERE city = %s
          AND reading_date >= CURRENT_DATE - %s
        ORDER BY reading_date ASC
        """,
        (canonical, days),
    )

    hourly_pairs = fetch_all(
        """
        SELECT pm25, wind_speed_ms, boundary_layer_height_m, humidity_pct,
               temperature_c, precipitation_mm
        FROM gold.mart_weather_pollution
        WHERE city = %s
          AND ts_utc >= NOW() - (%s || ' days')::interval
        """,
        (canonical, days),
    )

    pms = [float(r["pm25"]) for r in hourly_pairs if r.get("pm25") is not None]
    winds = [float(r["wind_speed_ms"]) for r in hourly_pairs if r.get("pm25") is not None and r.get("wind_speed_ms") is not None]
    pblhs = [float(r["boundary_layer_height_m"]) for r in hourly_pairs if r.get("pm25") is not None and r.get("boundary_layer_height_m") is not None]
    humids = [float(r["humidity_pct"]) for r in hourly_pairs if r.get("pm25") is not None and r.get("humidity_pct") is not None]

    wind_corr = _corr(winds, pms[: len(winds)])
    pblh_corr = _corr(pblhs, pms[: len(pblhs)])
    humid_corr = _corr(humids, pms[: len(humids)])

    # Plain-language insight grounded strictly in observed correlations & current values
    insights: list[str] = []
    if current and current.get("pm25") is not None:
        ws = current.get("wind_speed_ms")
        pblh = current.get("boundary_layer_height_m")
        if ws is not None and ws < 2.0:
            insights.append(
                f"{canonical} currently has calm winds ({ws:.1f} m/s {current['wind_cardinal']}), "
                "which limits horizontal dilution and can allow surface particles to accumulate."
            )
        elif ws is not None and ws >= 4.0:
            insights.append(
                f"Active winds ({ws:.1f} m/s {current['wind_cardinal']}) are helping disperse surface air pollutants."
            )
        if pblh is not None and pblh < 400:
            insights.append(
                f"The lower atmospheric mixing layer is shallow ({pblh:.0f} m), keeping emissions concentrated near ground level."
            )
    if wind_corr is not None and wind_corr <= -0.2:
        insights.append(
            f"Over the last {days} days, higher wind speeds in {canonical} have moderately corresponded with lower PM2.5 (correlation r = {wind_corr})."
        )
    if pblh_corr is not None and pblh_corr <= -0.2:
        insights.append(
            f"Deeper daytime atmospheric mixing height shows an inverse relationship with PM2.5 (r = {pblh_corr})."
        )
    if not insights:
        insights.append(
            f"Observed meteorology and pollution data for {canonical} over the past {days} days are available below; relationships vary across diurnal cycles and seasons."
        )

    return {
        "city": meta,
        "current": current,
        "hourly_forecast": hourly_forecast,
        "daily_forecast": daily_forecast,
        "history_daily": history_daily,
        "correlations": {
            "wind_vs_pm25": wind_corr,
            "mixing_height_vs_pm25": pblh_corr,
            "humidity_vs_pm25": humid_corr,
            "sample_hours": len(hourly_pairs),
        },
        "plain_language_insights": insights,
    }
