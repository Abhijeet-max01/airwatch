"""Pollution Comparison Laboratory & Research Data Export (CSV / JSON / Data Dictionary)."""

from __future__ import annotations

import csv
import io
from typing import Any, Literal

from airwatch.db import fetch_all
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

router = APIRouter(tags=["comparison-and-export"])

DATA_DICTIONARY = [
    {"field": "pm25", "unit": "µg/m³", "source": "OpenAQ v3 (CPCB / State PCBs)", "description": "Fine inhalable particulate matter <= 2.5 µm."},
    {"field": "pm10", "unit": "µg/m³", "source": "OpenAQ v3", "description": "Coarse + fine particulate matter <= 10 µm."},
    {"field": "no2", "unit": "µg/m³", "source": "OpenAQ v3", "description": "Nitrogen dioxide, largely from combustion and traffic."},
    {"field": "o3", "unit": "µg/m³", "source": "OpenAQ v3", "description": "Ground-level ozone formed photochemically."},
    {"field": "aqi_value", "unit": "0-500 index", "source": "AirWatch Silver (CPCB formula)", "description": "Maximum pollutant sub-index across rolling 24h PM2.5/PM10/NO2 and 8h O3; check `is_official_naqi` (>=3 pollutants)."},
    {"field": "boundary_layer_height_m", "unit": "meters (m)", "source": "Open-Meteo", "description": "Atmospheric mixing height; low values (<400m) trap surface pollutants."},
    {"field": "ventilation_index", "unit": "m²/s", "source": "Derived (wind_speed_ms * PBLH)", "description": "Combined horizontal and vertical atmospheric dilution capacity."},
    {"field": "cams_pm25", "unit": "µg/m³", "source": "Copernicus CAMS", "description": "Regional ~40km gridded atmospheric composition model."},
    {"field": "solar_radiation_kwh_m2", "unit": "kWh/m²/day", "source": "NASA POWER", "description": "Daily surface shortwave solar irradiance (2-5 day satellite lag)."},
]


@router.get("/api/v1/compare")
def compare_cities(
    cities: str = Query(default="Delhi,Mumbai,Bengaluru"),
    days: int = Query(default=30, ge=7, le=90),
) -> dict[str, Any]:
    """Compare multiple cities across pollutants, weather, exceedances, and ML regimes."""
    city_list = [c.strip() for c in cities.split(",") if c.strip()][:6]
    if not city_list:
        raise HTTPException(status_code=400, detail="Provide at least one city.")

    summary = fetch_all(
        """
        SELECT
            d.city,
            ROUND(AVG(d.avg_pm25)::numeric, 1) AS avg_pm25,
            ROUND(MAX(d.peak_pm25)::numeric, 1) AS peak_pm25,
            ROUND(AVG(d.avg_pm10)::numeric, 1) AS avg_pm10,
            ROUND(AVG(d.avg_no2)::numeric, 1) AS avg_no2,
            ROUND(AVG(d.avg_o3)::numeric, 1) AS avg_o3,
            ROUND(AVG(d.avg_temp_c)::numeric, 1) AS avg_temp_c,
            ROUND(AVG(d.avg_wind_speed_ms)::numeric, 2) AS avg_wind_ms,
            ROUND(AVG(d.avg_pblh_m)::numeric, 0) AS avg_pblh_m,
            ROUND(SUM(COALESCE(d.total_precip_mm, 0))::numeric, 1) AS total_precip_mm,
            COUNT(*) AS days_tracked,
            COUNT(*) FILTER (WHERE d.above_naaqs) AS days_above_naaqs,
            ROUND((100.0 * COUNT(*) FILTER (WHERE d.above_naaqs) / GREATEST(COUNT(*), 1))::numeric, 1) AS pct_above_naaqs
        FROM gold.mart_city_daily d
        WHERE LOWER(d.city) = ANY(%s)
          AND d.reading_date >= CURRENT_DATE - %s
        GROUP BY d.city
        ORDER BY avg_pm25 DESC NULLS LAST
        """,
        ([c.lower() for c in city_list], days),
    )

    series = fetch_all(
        """
        SELECT reading_date, city, avg_pm25, avg_pm10, avg_no2, avg_o3,
               avg_temp_c, avg_humidity_pct, avg_wind_speed_ms, avg_pblh_m,
               avg_cams_pm25, aqi_value, aqi_category
        FROM gold.mart_city_daily
        WHERE LOWER(city) = ANY(%s)
          AND reading_date >= CURRENT_DATE - %s
        ORDER BY reading_date ASC, city ASC
        """,
        ([c.lower() for c in city_list], days),
    )

    return {
        "cities_requested": city_list,
        "days": days,
        "summary": summary,
        "daily_series": series,
    }


@router.get("/api/v1/export/dictionary")
def get_data_dictionary() -> dict[str, Any]:
    """Return dataset definitions, units, sources, and licensing/attribution notes."""
    return {
        "timezone_standard": "All hourly/daily analytics provide `ts_ist` (Asia/Kolkata, UTC+5:30) and `ts_utc`.",
        "attribution": "Ground sensors: OpenAQ v3 (CPCB & Indian State PCBs). Weather/CAMS: Open-Meteo & Copernicus. Satellite/Events: NASA POWER & NASA EONET.",
        "fields": DATA_DICTIONARY,
    }


@router.get("/api/v1/export/data")
def export_dataset(
    dataset: Literal["daily", "hourly", "stations", "events", "forecasts", "model_runs"] = Query(default="daily"),
    city: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=90),
    format: Literal["csv", "json"] = Query(default="csv"),
) -> Any:
    """Export analytical Gold/ML datasets as CSV or JSON for research & external tools."""
    params: list[Any] = []
    if dataset == "daily":
        sql = "SELECT * FROM gold.mart_city_daily WHERE reading_date >= CURRENT_DATE - %s"
        params.append(days)
        if city:
            sql += " AND LOWER(city) = LOWER(%s)"
            params.append(city)
        sql += " ORDER BY reading_date DESC, city ASC LIMIT 5000"
    elif dataset == "hourly":
        sql = "SELECT * FROM gold.mart_city_hourly WHERE ts_utc >= NOW() - (%s || ' days')::interval"
        params.append(days)
        if city:
            sql += " AND LOWER(city) = LOWER(%s)"
            params.append(city)
        sql += " ORDER BY ts_utc DESC, city ASC LIMIT 5000"
    elif dataset == "stations":
        sql = "SELECT * FROM gold.mart_station_reliability"
        if city:
            sql += " WHERE LOWER(city) = LOWER(%s)"
            params.append(city)
        sql += " ORDER BY city, rank_in_city"
    elif dataset == "events":
        sql = "SELECT * FROM gold.mart_spatial_events_impact ORDER BY event_date DESC, distance_km ASC LIMIT 1000"
    elif dataset == "forecasts":
        sql = "SELECT * FROM ml.forecasts ORDER BY city, horizon_hours, issued_at DESC LIMIT 1000"
    else:
        sql = "SELECT model_run_id, model_name, task_type, horizon_hours, n_train_rows, n_val_rows, rmse, mae, r2, baseline_rmse, f1_score, roc_auc, is_champion, created_at FROM ml.model_runs ORDER BY created_at DESC LIMIT 200"

    rows = fetch_all(sql, tuple(params) if params else None)

    if format == "json":
        return {"dataset": dataset, "row_count": len(rows), "rows": rows}

    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for r in rows:
            writer.writerow({k: ("" if v is None else str(v)) for k, v in r.items()})
    else:
        buf.write("message\nNo matching rows found\n")

    buf.seek(0)
    filename = f"airwatch_{dataset}_{city or 'india'}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
