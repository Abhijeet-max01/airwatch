"""City-level environmental analytics, time series, diurnal profiles, and weather correlation."""

from __future__ import annotations

from typing import Any

from airwatch.db import fetch_all, fetch_one
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/v1/cities", tags=["cities"])


@router.get("")
def list_cities() -> dict[str, Any]:
    """List all tracked cities with latest metrics and 30-day leaderboard stats."""
    rows = fetch_all(
        """
        SELECT
            c.city, c.state, c.region, c.lat, c.lon, c.elevation_m, c.population_millions,
            lb.avg_pm25, lb.peak_pm25, lb.avg_aqi, lb.dominant_aqi_category,
            lb.pct_days_above_naaqs, lb.usable_stations, lb.total_stations,
            lb.avg_station_reliability, lb.pollution_rank,
            reg.regime_label
        FROM bronze.raw_cities c
        LEFT JOIN gold.mart_city_leaderboard lb ON lb.city = c.city
        LEFT JOIN ml.city_regimes reg ON reg.city = c.city
        ORDER BY COALESCE(lb.pollution_rank, 999), c.city
        """
    )
    return {"cities": rows}


@router.get("/{city}")
def get_city_detail(
    city: str,
    days: int = Query(default=30, ge=7, le=90),
) -> dict[str, Any]:
    """Return comprehensive analytics for a single city."""
    meta = fetch_one(
        """
        SELECT c.*, reg.regime_label, reg.summary AS regime_summary
        FROM bronze.raw_cities c
        LEFT JOIN ml.city_regimes reg ON reg.city = c.city
        WHERE LOWER(c.city) = LOWER(%s)
        """,
        (city,),
    )
    if not meta:
        raise HTTPException(status_code=404, detail=f"City '{city}' not found.")

    canonical_city = meta["city"]

    daily = fetch_all(
        """
        SELECT reading_date, avg_pm25, peak_pm25, avg_pm10, avg_no2, avg_o3,
               avg_temp_c, avg_feels_like_c, avg_humidity_pct, avg_wind_speed_ms, avg_pblh_m,
               total_precip_mm, avg_cloud_cover_pct, avg_visibility_m, max_uv_index,
               avg_cams_pm25, avg_cams_dust, solar_radiation_kwh_m2,
               hours_reporting, is_complete_day, aqi_value, aqi_category, is_official_naqi,
               above_naaqs, above_who
        FROM gold.mart_city_daily
        WHERE city = %s
          AND reading_date >= CURRENT_DATE - %s
        ORDER BY reading_date ASC
        """,
        (canonical_city, days),
    )

    recent_hourly = fetch_all(
        """
        SELECT ts_ist, pm25, pm10, no2, o3, aqi_value, aqi_category, is_official_naqi, aqi_basis,
               temperature_c, apparent_temperature_c, humidity_pct, wind_speed_ms,
               wind_direction_deg, precipitation_mm, cloud_cover_pct, visibility_m,
               boundary_layer_height_m, ventilation_index, uv_index, cams_pm25
        FROM gold.mart_city_hourly
        WHERE city = %s
        ORDER BY ts_utc DESC
        LIMIT 72
        """,
        (canonical_city,),
    )
    recent_hourly.reverse()

    diurnal = fetch_all(
        """
        SELECT hour_of_day, avg_pm25, avg_pm10, avg_no2, avg_o3,
               avg_pblh_m, avg_wind_speed_ms, samples, cleanest_rank
        FROM gold.mart_city_diurnal_profile
        WHERE city = %s
        ORDER BY hour_of_day ASC
        """,
        (canonical_city,),
    )

    weather_regimes = fetch_all(
        """
        SELECT dispersion_regime,
               COUNT(*) AS hours,
               ROUND(AVG(pm25)::numeric, 1) AS avg_pm25,
               ROUND(AVG(wind_speed_ms)::numeric, 2) AS avg_wind_ms,
               ROUND(AVG(boundary_layer_height_m)::numeric, 0) AS avg_pblh_m
        FROM gold.mart_weather_pollution
        WHERE city = %s
        GROUP BY dispersion_regime
        ORDER BY avg_pm25 DESC
        """,
        (canonical_city,),
    )

    sat_vs_ground = fetch_all(
        """
        SELECT reading_date,
               ROUND(AVG(ground_pm25)::numeric, 1) AS ground_pm25,
               ROUND(AVG(satellite_cams_pm25)::numeric, 1) AS satellite_cams_pm25,
               ROUND(AVG(abs_error_pm25)::numeric, 1) AS abs_error_pm25
        FROM gold.mart_satellite_vs_ground
        WHERE city = %s
        GROUP BY reading_date
        ORDER BY reading_date DESC
        LIMIT 30
        """,
        (canonical_city,),
    )
    sat_vs_ground.reverse()

    stations = fetch_all(
        """
        SELECT location_id, station_name, agency, lat, lon, readings,
               coverage, stuck_share, anomaly_share, reliability_score,
               is_usable, quality_note, last_reading
        FROM gold.mart_station_reliability
        WHERE city = %s
        ORDER BY rank_in_city ASC
        """,
        (canonical_city,),
    )

    forecasts = fetch_all(
        """
        SELECT DISTINCT ON (horizon_hours)
            horizon_hours, issued_at, target_ts_utc, model_name,
            predicted_pm25, lower_ci_pm25, upper_ci_pm25,
            predicted_aqi, predicted_category, spike_risk_prob,
            risk_level, top_drivers
        FROM ml.forecasts
        WHERE city = %s
        ORDER BY horizon_hours ASC, issued_at DESC
        """,
        (canonical_city,),
    )

    return {
        "city": meta,
        "daily": daily,
        "recent_hourly": recent_hourly,
        "diurnal_profile": diurnal,
        "weather_regimes": weather_regimes,
        "satellite_vs_ground": sat_vs_ground,
        "stations": stations,
        "forecasts": forecasts,
    }
