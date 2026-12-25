"""Pollution Investigation Centre API: analyze what changed, when, weather context & evidence."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from airwatch.db import fetch_all, fetch_one
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/v1/investigate", tags=["investigation"])


def _avg_field(rows: list[dict[str, Any]], key: str) -> float | None:
    vals = [float(r[key]) for r in rows if r.get(key) is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def _pct_change(before: float | None, during: float | None) -> float | None:
    if before is None or during is None or before == 0:
        return None
    return round(((during - before) / before) * 100.0, 1)


@router.get("")
def investigate_pollution_episode(
    city: str = Query(default="Delhi"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
) -> dict[str, Any]:
    """Investigate pollutant, weather, event, and sensor-reliability shifts over a selected period."""
    meta = fetch_one("SELECT * FROM bronze.raw_cities WHERE LOWER(city) = LOWER(%s)", (city,))
    if not meta:
        raise HTTPException(status_code=404, detail=f"City '{city}' not found.")
    canonical = meta["city"]

    latest_row = fetch_one(
        "SELECT MAX(reading_date) AS max_d, MIN(reading_date) AS min_d FROM gold.mart_city_daily WHERE city = %s",
        (canonical,),
    )
    max_d = latest_row["max_d"] if latest_row and latest_row["max_d"] else date.today()
    if end_date is None:
        end_date = max_d
    if start_date is None:
        start_date = end_date - timedelta(days=6)
    if start_date > end_date:
        raise HTTPException(status_code=400, detail="start_date must be <= end_date")

    span_days = (end_date - start_date).days + 1
    baseline_end = start_date - timedelta(days=1)
    baseline_start = baseline_end - timedelta(days=span_days - 1)
    after_end = end_date + timedelta(days=2)

    timeline = fetch_all(
        """
        SELECT reading_date, avg_pm25, peak_pm25, avg_pm10, avg_no2, avg_o3,
               avg_temp_c, avg_humidity_pct, avg_wind_speed_ms, avg_pblh_m,
               total_precip_mm, avg_cams_pm25, avg_cams_dust, solar_radiation_kwh_m2,
               hours_reporting, aqi_value, aqi_category, is_official_naqi
        FROM gold.mart_city_daily
        WHERE city = %s
          AND reading_date BETWEEN %s AND %s
        ORDER BY reading_date ASC
        """,
        (canonical, baseline_start, after_end),
    )

    before_rows = [r for r in timeline if baseline_start <= r["reading_date"] <= baseline_end]
    during_rows = [r for r in timeline if start_date <= r["reading_date"] <= end_date]
    after_rows = [r for r in timeline if r["reading_date"] > end_date]

    hourly_detail = fetch_all(
        """
        SELECT ts_ist, pm25, pm10, no2, o3, wind_speed_ms, wind_direction_deg,
               boundary_layer_height_m, temperature_c, humidity_pct, precipitation_mm, cams_pm25
        FROM gold.mart_city_hourly
        WHERE city = %s
          AND ts_ist::date BETWEEN %s AND %s
        ORDER BY ts_utc ASC
        """,
        (canonical, start_date, end_date),
    )

    events = fetch_all(
        """
        SELECT event_id, title, category, status, event_date_ist, distance_km,
               city_pm25_event_day, city_pm25_next_day, next_day_pm25_delta, source_url
        FROM gold.mart_spatial_events_impact
        WHERE city = %s
          AND event_date_ist BETWEEN %s AND %s
        ORDER BY distance_km ASC
        """,
        (canonical, start_date - timedelta(days=3), end_date),
    )

    stations = fetch_all(
        """
        SELECT station_name, agency, coverage, stuck_share, anomaly_share,
               reliability_score, is_usable, quality_note
        FROM gold.mart_station_reliability
        WHERE city = %s
        ORDER BY reliability_score DESC
        """,
        (canonical,),
    )

    metrics = {
        "pm25": {
            "before": _avg_field(before_rows, "avg_pm25"),
            "during": _avg_field(during_rows, "avg_pm25"),
            "after": _avg_field(after_rows, "avg_pm25"),
        },
        "pm10": {
            "before": _avg_field(before_rows, "avg_pm10"),
            "during": _avg_field(during_rows, "avg_pm10"),
            "after": _avg_field(after_rows, "avg_pm10"),
        },
        "no2": {
            "before": _avg_field(before_rows, "avg_no2"),
            "during": _avg_field(during_rows, "avg_no2"),
        },
        "o3": {
            "before": _avg_field(before_rows, "avg_o3"),
            "during": _avg_field(during_rows, "avg_o3"),
        },
        "wind_speed_ms": {
            "before": _avg_field(before_rows, "avg_wind_speed_ms"),
            "during": _avg_field(during_rows, "avg_wind_speed_ms"),
        },
        "boundary_layer_height_m": {
            "before": _avg_field(before_rows, "avg_pblh_m"),
            "during": _avg_field(during_rows, "avg_pblh_m"),
        },
        "humidity_pct": {
            "before": _avg_field(before_rows, "avg_humidity_pct"),
            "during": _avg_field(during_rows, "avg_humidity_pct"),
        },
        "precip_mm": {
            "before": round(sum(float(r["total_precip_mm"] or 0) for r in before_rows), 1),
            "during": round(sum(float(r["total_precip_mm"] or 0) for r in during_rows), 1),
        },
    }
    pm25_pct = _pct_change(metrics["pm25"]["before"], metrics["pm25"]["during"])
    metrics["pm25"]["pct_change"] = pm25_pct

    # Peak day inside investigation window
    peak_day = max(
        (r for r in during_rows if r.get("peak_pm25") is not None),
        key=lambda r: float(r["peak_pm25"]),
        default=None,
    )

    # Evidence-separated findings (Observed Facts vs Statistical/Weather Factors vs Confidence)
    observed_facts: list[str] = []
    contributing_factors: list[str] = []

    pm_before, pm_during = metrics["pm25"]["before"], metrics["pm25"]["during"]
    if pm_during is not None and pm_before is not None:
        direction = "rose" if pm_during > pm_before else "fell"
        observed_facts.append(
            f"Average fine particulate matter (PM2.5) in {canonical} {direction} from {pm_before} µg/m³ "
            f"(prior {span_days}d baseline) to {pm_during} µg/m³ during {start_date} to {end_date}"
            + (f" ({pm25_pct:+.1f}%)." if pm25_pct is not None else ".")
        )
    elif pm_during is not None:
        observed_facts.append(
            f"During {start_date} to {end_date}, {canonical} recorded an average PM2.5 of {pm_during} µg/m³ (prior baseline window has insufficient records)."
        )

    if peak_day:
        observed_facts.append(
            f"Peak hourly PM2.5 reached {peak_day['peak_pm25']} µg/m³ on {peak_day['reading_date']} "
            f"(daily category: {peak_day['aqi_category']})."
        )

    ws_before, ws_during = metrics["wind_speed_ms"]["before"], metrics["wind_speed_ms"]["during"]
    pblh_before, pblh_during = (
        metrics["boundary_layer_height_m"]["before"],
        metrics["boundary_layer_height_m"]["during"],
    )
    if ws_during is not None and ws_during < 2.2:
        contributing_factors.append(
            f"Low wind speeds averaged {ws_during} m/s"
            + (f" (compared with {ws_before} m/s in the prior period)" if ws_before else "")
            + ", a condition commonly associated with slower horizontal dispersion."
        )
    if pblh_during is not None and pblh_during < 500:
        contributing_factors.append(
            f"Shallow atmospheric mixing layer averaged {pblh_during:.0f} m"
            + (f" vs {pblh_before:.0f} m earlier" if pblh_before else "")
            + ", which restricts vertical dilution near the ground."
        )
    if metrics["precip_mm"]["during"] == 0 and metrics["precip_mm"]["before"] > 2.0:
        contributing_factors.append(
            f"Dry conditions persisted (0 mm rain vs {metrics['precip_mm']['before']} mm earlier), reducing wet particle washout."
        )
    if events:
        contributing_factors.append(
            f"{len(events)} NASA EONET natural event(s) occurred within 600 km (closest: '{events[0]['title']}' at {events[0]['distance_km']} km); regional transport cannot be confirmed from distance alone without trajectory modeling."
        )

    usable_count = sum(1 for s in stations if s["is_usable"])
    confidence = (
        "High"
        if usable_count >= 2 and len(during_rows) >= max(1, span_days // 2)
        else "Moderate"
        if usable_count >= 1 and during_rows
        else "Low"
    )

    return {
        "city": canonical,
        "window": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "baseline_start": baseline_start.isoformat(),
            "baseline_end": baseline_end.isoformat(),
            "days": span_days,
        },
        "metrics": metrics,
        "timeline": timeline,
        "hourly_detail": hourly_detail,
        "nearby_events": events,
        "stations": stations,
        "assessment": {
            "confidence": confidence,
            "usable_stations": usable_count,
            "total_stations": len(stations),
            "observed_facts": observed_facts,
            "possible_contributing_factors": contributing_factors,
            "limitation_note": (
                "Findings summarize observed monitoring-station averages, regional meteorology, and nearby hazard logs. "
                "Specific emission sources (e.g., individual factories or traffic corridors) are not attributed without source-apportionment data."
            ),
        },
    }
