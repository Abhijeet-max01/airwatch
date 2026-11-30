# ADR-004: Medallion Lakehouse Schema & Multi-Source Environmental Expansion

**Date:** 29 November 2026
**Status:** Accepted

## Context
The v1/v2 prototype stored all raw and transformed tables inside PostgreSQL's `public` schema, omitted historical weather backfill (due to OpenWeather free tier only serving current snapshots), and ran only single-pollutant PM2.5 analytics.

## Decision
1. **Strict PostgreSQL Schema Isolation:** Partition the warehouse into `bronze`, `silver`, `gold`, `ml`, `ops`, and `app` schemas via `pipelines/init_db.py` and a custom dbt `generate_schema_name` macro.
2. **Multi-Source Expansion:**
   - **OpenAQ v3:** Expand from PM2.5-only to `pm25`, `pm10`, `no2`, and `o3` across up to 15 Indian cities and 4 stations/city, with a 48-hour lookback window on incremental runs to recover delayed CPCB/state PCB uploads.
   - **Open-Meteo Weather & Elevation:** Free, zero-key hourly meteorology including `boundary_layer_height` (PBLH) and 90-day historical backfill.
   - **Copernicus CAMS Air Quality (via Open-Meteo):** Hourly satellite/modelled PM2.5, PM10, NO2, O3, desert dust, and UV index to enable ground vs. satellite verification.
   - **NASA POWER & NASA EONET:** Daily solar irradiance (`ALLSKY_SFC_SW_DWN`) and GeoJSON wildfire/dust hazard events for spatial proximity analysis.
   - **OpenWeather (Optional):** Preserved as an optional real-time cross-validation source when `OPENWEATHER_API_KEY` is configured.

## Consequences
- `dbt build` runs cleanly on a fresh database without colliding with legacy `public` tables.
- All external ingestion runs are audited in `ops.pipeline_runs` and validated with Pydantic data contracts before Bronze insertion.
