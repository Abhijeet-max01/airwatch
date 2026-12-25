"""Geospatial map layers: cities, weather overlays, ground stations, NASA EONET events, and sensitive places."""

from __future__ import annotations

from typing import Any

from airwatch.db import fetch_all
from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/map", tags=["map"])


@router.get("")
def get_map_layers() -> dict[str, Any]:
    """Return city AQ + weather markers, ground stations with reliability, hazard events, and public places."""
    cities = fetch_all(
        """
        WITH latest AS (
            SELECT DISTINCT ON (city)
                city, ts_ist, pm25, pm10, no2, o3, aqi_value, aqi_category, is_official_naqi,
                temperature_c, apparent_temperature_c, humidity_pct,
                wind_speed_ms, wind_direction_deg, precipitation_mm,
                cloud_cover_pct, visibility_m, boundary_layer_height_m, cams_pm25
            FROM gold.mart_city_hourly
            WHERE pm25 IS NOT NULL
            ORDER BY city, ts_utc DESC
        )
        SELECT
            c.city, c.state, c.region, c.lat, c.lon, c.population_millions,
            l.ts_ist, l.pm25, l.pm10, l.no2, l.o3, l.aqi_value, l.aqi_category, l.is_official_naqi,
            l.temperature_c, l.apparent_temperature_c, l.humidity_pct,
            l.wind_speed_ms, l.wind_direction_deg, l.precipitation_mm,
            l.cloud_cover_pct, l.visibility_m, l.boundary_layer_height_m, l.cams_pm25
        FROM bronze.raw_cities c
        LEFT JOIN latest l ON l.city = c.city
        ORDER BY c.city
        """
    )

    stations = fetch_all(
        """
        WITH latest_pm AS (
            SELECT DISTINCT ON (location_id)
                location_id, ts_utc AS latest_reading_utc, value AS latest_pm25
            FROM bronze.raw_aq_measurements
            WHERE parameter = 'pm25' AND value >= 0 AND value <= 1000
            ORDER BY location_id, ts_utc DESC
        )
        SELECT
            s.location_id, s.name, s.city, s.agency, s.lat, s.lon,
            s.parameters, s.is_active, s.is_monitored, s.last_utc,
            q.is_usable, q.reliability_score, q.quality_note, q.coverage,
            lp.latest_pm25, lp.latest_reading_utc
        FROM bronze.raw_stations s
        LEFT JOIN gold.mart_station_reliability q ON q.location_id = s.location_id
        LEFT JOIN latest_pm lp ON lp.location_id = s.location_id
        WHERE s.is_monitored = TRUE OR q.location_id IS NOT NULL
        ORDER BY s.city, s.location_id
        """
    )

    events = fetch_all(
        """
        SELECT DISTINCT ON (event_id)
            event_id, title, category, status, event_date_ist,
            event_lat AS lat, event_lon AS lon, city AS nearest_city,
            distance_km, city_pm25_event_day, city_pm25_next_day,
            next_day_pm25_delta, source_url
        FROM gold.mart_spatial_events_impact
        ORDER BY event_id, distance_km ASC
        LIMIT 100
        """
    )

    sensitive_locations = fetch_all(
        "SELECT location_key, name, category, city, lat, lon, notes FROM app.sensitive_locations ORDER BY city, name"
    )

    return {
        "cities": cities,
        "stations": stations,
        "events": events,
        "sensitive_locations": sensitive_locations,
    }
