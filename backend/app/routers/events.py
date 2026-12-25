"""Environmental Event Impact Tracker API (NASA EONET wildfires, dust & haze)."""

from __future__ import annotations

from typing import Any

from airwatch.db import fetch_all
from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/events", tags=["environmental-events"])


@router.get("")
def list_environmental_events(
    city: str | None = Query(default=None),
    category: str | None = Query(default=None),
) -> dict[str, Any]:
    """List NASA EONET hazard events with nearest monitored cities, wind context, and before/after PM2.5."""
    where_clauses = ["1=1"]
    params: list[Any] = []
    if city:
        where_clauses.append("LOWER(s.city) = LOWER(%s)")
        params.append(city)
    if category:
        where_clauses.append("LOWER(s.category) = LOWER(%s)")
        params.append(category)

    sql = f"""
        SELECT
            s.event_id, s.title, s.category, s.status, s.event_date, s.event_date_ist,
            s.event_lat AS lat, s.event_lon AS lon, s.city, s.distance_km, s.source_url,
            d_prev.avg_pm25 AS city_pm25_day_before,
            s.city_pm25_event_day,
            s.city_pm25_next_day,
            d_plus2.avg_pm25 AS city_pm25_day_after_2,
            s.next_day_pm25_delta,
            d_ev.avg_wind_speed_ms AS city_wind_ms,
            d_ev.avg_pblh_m AS city_pblh_m
        FROM gold.mart_spatial_events_impact s
        LEFT JOIN gold.mart_city_daily d_prev
          ON d_prev.city = s.city AND d_prev.reading_date = s.event_date_ist - 1
        LEFT JOIN gold.mart_city_daily d_ev
          ON d_ev.city = s.city AND d_ev.reading_date = s.event_date_ist
        LEFT JOIN gold.mart_city_daily d_plus2
          ON d_plus2.city = s.city AND d_plus2.reading_date = s.event_date_ist + 2
        WHERE {' AND '.join(where_clauses)}
        ORDER BY s.event_date DESC, s.distance_km ASC
        LIMIT 120
    """
    impacts = fetch_all(sql, tuple(params) if params else None)

    raw_events = fetch_all(
        """
        SELECT event_id, title, category, status, event_date, lat, lon, source_url
        FROM bronze.raw_env_events
        ORDER BY event_date DESC
        LIMIT 60
        """
    )

    return {
        "city_impacts": impacts,
        "global_recent_events": raw_events,
        "methodology_note": (
            "Proximity matches NASA EONET hazard coordinates within 600 km of monitored Indian cities. "
            "Co-occurring PM2.5 changes indicate temporal association, not proven causal attribution."
        ),
    }
