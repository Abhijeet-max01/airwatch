# ADR-006: Weather-Pollution Separation, True CPCB Rolling NAQI, and Decision-Support Hubs

- **Status:** Accepted (Implemented Dec 2026)
- **Context:** Auditing the initial production deployment revealed three critical correctness and usability gaps:
  1. `bronze.raw_weather_hourly` stored future 3-day forecasts alongside observed hours without separating them, distorting observed freshness SLAs and historical weather averages.
  2. `silver.int_city_hourly_clean` computed CPCB sub-indices from instantaneous hourly concentrations rather than rolling 24h (PM2.5/PM10/NO2) and 8h (O3) averages and did not flag whether the CPCB 3-pollutant rule was met.
  3. Open-Meteo requests across 15 cities lacked inter-request pacing / `429 Retry-After` handling, and NASA EONET transient timeouts aborted downstream daily ML/briefing steps.
- **Decision:**
  1. Add `is_forecast` (`ts_utc > now()`) plus `apparent_temperature_c`, `precipitation_prob_pct`, `cloud_cover_pct`, `visibility_m`, and `uv_index` to Bronze/Silver weather models, splitting `silver.stg_weather_hourly` (`is_forecast = FALSE`) and `silver.stg_weather_forecast` (`is_forecast = TRUE`).
  2. Implement trailing CPCB rolling windows in `int_city_hourly_clean.sql` (`pollutants_reporting`, `is_official_naqi`, `aqi_basis`) so the UI explicitly marks sub-index estimates vs. official multi-pollutant NAQI.
  3. Expand ML forecasting to 5 causal horizons (`1h`, `6h`, `24h`, `48h`, `72h`) using `scikit-learn` (`Ridge`, `HistGradientBoosting`, `ExtraTrees` — avoiding Windows `lightgbm` access violations) with persisted out-of-sample `ml.forecast_backtests`.
  4. Add decision-support modules grounded strictly in existing Medallion data: Weather Intelligence (`/weather`), Pollution Investigation Centre (`/investigate`), Outdoor Activity Planner (`/planner`), Comparison Lab & CSV/JSON Exports (`/compare`, `/api/v1/export/*`), Event Impact Tracker (`/events`), and Nearest-Station Sensitive Places + Moderated Community Reporting (`/places`).
- **Consequences:** All analytics clearly distinguish observed values, forecasts, and non-causal associations; weather and AQ freshness checks (`<= 6h`) accurately monitor live ingestion without failing on future forecast timestamps.
