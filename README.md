# AirWatch — Environmental & Air Quality Intelligence Platform

> End-to-end **Data Engineering**, **Machine Learning**, **Grounded AI**, and **Full-Stack Geospatial Platform** monitoring air quality, atmospheric dispersion, and environmental hazards across India.

Originally created during a 2nd-year Data Engineering internship (*Foundations of Data Engineering*, June–July 2026) and rebuilt into a full Medallion lakehouse + ML + AI web platform.

## Live Deployed Platform

| Component | Host | Public URL |
|---|---|---|
| **Web Application (Next.js)** | Vercel | https://airwatch-woad.vercel.app/ |
| **REST API & AI/ML Backend (FastAPI)** | Render | https://airwatch-api-b0m6.onrender.com/docs |
| **Health Endpoint** | Render | https://airwatch-api-b0m6.onrender.com/health |
| **Warehouse** | Supabase (PostgreSQL) | Connected (`bronze`, `silver`, `gold`, `ml`, `ops`, `app`) |
| **Scheduled Pipelines & CI** | GitHub Actions | Hourly & Daily cron workflows + CI |

*(Note: The Render Free backend sleeps after 15 minutes of inactivity; the first request after idle may take ~40–50 seconds to wake.)*

---

## System Architecture

```mermaid
flowchart LR
    subgraph Sources["External Data Sources"]
        OAQ["OpenAQ v3<br/>(PM2.5, PM10, NO2, O3)"]
        OM["Open-Meteo Weather & Elevation<br/>(Wind, Temp, RH, PBLH)"]
        CAMS["Copernicus CAMS<br/>(Satellite/Model AQ + Dust)"]
        NASA["NASA POWER & NASA EONET<br/>(Solar Irradiance + Fire/Dust GeoJSON)"]
    end

    subgraph Orchestration["Data Platform (Python + Prefect + GitHub Actions)"]
        ING["Incremental & 90d Backfill Ingestion<br/>Pydantic Contracts · Retries · Watermarks"]
        ANOM["Incremental Anomaly Engine<br/>Hampel + Stuck Sensor + Isolation Forest"]
        ML["ML Forecasting & Risk<br/>Ridge · HistGB · LightGBM · KMeans"]
    end

    subgraph Warehouse["PostgreSQL Medallion Warehouse"]
        BRZ["bronze.*<br/>raw_cities, raw_stations, raw_aq_measurements,<br/>raw_weather_hourly, raw_cams_aq_hourly,<br/>raw_nasa_power_daily, raw_env_events"]
        SLV["silver.* (dbt)<br/>stg_* · int_station_quality · int_city_hourly_clean (NAQI)"]
        GLD["gold.* (dbt)<br/>mart_city_hourly, mart_city_daily, leaderboard,<br/>diurnal_profile, weather_pollution, satellite_vs_ground,<br/>spatial_events_impact, station_reliability"]
        OBS["ml.* · ops.* · app.*<br/>forecasts, model_runs, city_regimes,<br/>pipeline_runs, dq_checks, alerts, ai_reports"]
    end

    subgraph Serving["Full-Stack Product"]
        API["FastAPI Backend<br/>REST API + Grounded RAG + AST-Validated NL2SQL"]
        UI["Next.js + TypeScript + Tailwind<br/>Leaflet Map · Recharts · AI Chat · Data Observatory"]
    end

    OAQ & OM & CAMS & NASA --> ING --> BRZ
    BRZ --> ANOM --> SLV --> GLD
    GLD --> ML --> OBS
    GLD & OBS --> API --> UI
```

---

## Core Capabilities

### 1. Data Engineering & Medallion Warehouse (`data_platform/` & `warehouse_dbt/`)
- **Multi-Source Ingestion:** OpenAQ v3 (`pm25`, `pm10`, `no2`, `o3`), Open-Meteo Observed & 7-Day Forecast Meteorology (including `temperature_c`, `apparent_temperature_c`, `precipitation_prob_pct`, `cloud_cover_pct`, `visibility_m`, `uv_index`, `boundary_layer_height`), Open-Meteo Elevation, Copernicus CAMS Air Quality & Dust, NASA POWER Solar Irradiance, NASA EONET Wildfires/Dust GeoJSON (with non-fatal degradation), plus optional OpenWeather cross-check.
- **Correct Observation vs. Forecast Separation:** `bronze.raw_weather_hourly` explicitly flags future timestamps (`is_forecast = TRUE`) so dbt creates separate observed (`silver.stg_weather_hourly`) and forecast (`silver.stg_weather_forecast`) layers and freshness SLAs measure real observed ingestion (`<= 6h`).
- **True CPCB 24h / 8h NAQI Calculation:** `silver.int_city_hourly_clean` applies official India CPCB rolling averages (24h PM2.5/PM10/NO2, 8h O3) and flags `is_official_naqi` (`>= 3` pollutants) versus estimated sub-index fallback (`< 3` pollutants).
- **Incremental + 90-Day Backfill:** Primary-key upsert deduplication, Open-Meteo pacing + `429 Retry-After` handling, `bronze.ingestion_watermarks`, and a 48-hour lookback window to catch late government station uploads.
- **Data Contracts & Quality Gates:** Pydantic ingestion contracts (`AQMeasurementContract`, `WeatherHourlyContract`), dbt singular + schema tests (`44/44` passing), and runtime checks persisted to `ops.dq_checks`.
- **Observability & Open Exports:** Every CLI/Prefect job logs start/end, duration, ingested/rejected counts, and errors to `ops.pipeline_runs`, while `/api/v1/export/data` and `/api/v1/export/dictionary` serve standardized CSV/JSON datasets.

### 2. Machine Learning (`airwatch.ml`)
- **Multi-Detector Sensor Anomaly Engine:** Combines per-station rolling MAD Hampel filter (`|z| > 6`), consecutive stuck-sensor detection (`>= 12h` identical values), physical bounds, and `IsolationForest` into `ml.anomaly_events` without truncating history.
- **Multi-Horizon Walk-Forward Forecasting (1h, 6h, 24h, 48h, 72h):** Strictly causal feature engineering (lagged pollutants, causal 1h/6h/24h deltas, wind `(u, v)` vectors, ventilation index `wind * PBLH`, humidity, CAMS PM2.5, cyclic target hour) evaluated with chronological `TimeSeriesSplit` comparing **Persistence Baseline** vs. **Ridge**, **HistGradientBoosting**, and **ExtraTrees** (`ml.model_runs`) plus persisted out-of-sample `ml.forecast_backtests`. Forecasts include 80% empirical confidence intervals and top feature drivers (`ml.forecasts`).
- **Risk Classification & Regimes:** 24h India NAAQS (`> 60 µg/m³`) exceedance classifier + `KMeans` city pollution condition clustering in plain-language regime labels (`ml.city_regimes`) + automated alerting (`ops.alerts`).

### 3. Grounded AI & NL-to-SQL (`airwatch.ai`)
- **Environmental AI Assistant:** Supports Google Gemini (`GEMINI_API_KEY`) or OpenAI-compatible APIs (`OPENAI_API_KEY`) with a deterministic data-grounded fallback when no LLM key is set. Retrieves live `gold`/`ml`/`ops` database context plus TF-IDF RAG domain docs (`airwatch.ai.knowledge`), returning structured evidence tables and follow-up suggestions while clearly separating observed facts from ML forecasts.
- **AST-Validated NL-to-SQL (`airwatch.ai.nl2sql`):** Parses SQL with `sqlglot` to enforce single-statement `SELECT` queries restricted to `gold`, `silver`, `ml`, and `ops` schemas, bounded `LIMIT`, and PostgreSQL `BEGIN READ ONLY` transactions with 5s statement timeouts.
- **Automated Daily, Weekly & City Briefings:** Grounded national or city-specific reports with period-over-period comparisons stored in `app.ai_reports` and exportable to PDF (print) or JSON.

### 4. Backend (`backend/`) & Frontend (`frontend/`)
- **FastAPI REST API:** Modular routers (`/api/v1/overview`, `/weather`, `/investigate`, `/events`, `/planner`, `/compare`, `/locations`, `/community`, `/cities`, `/map`, `/ml`, `/pipeline`, `/export/*`, `/ai`), rate limiting (`slowapi`), `X-Admin-Key` protection for trigger endpoints, and `/health` DB verification.
- **Next.js 15 + TypeScript + Tailwind CSS UI (Dual-Audience Design):**
  - Command Center Overview (`/`)
  - Weather Intelligence (`/weather`)
  - Pollution Investigation Centre (`/investigate`)
  - Activity & Exposure Planner (`/planner`)
  - Comparison Laboratory (`/compare`)
  - Interactive Leaflet Geospatial Map (`/map`)
  - City Environmental Dashboards (`/cities`, `/cities/[city]`)
  - Environmental Event Impact Tracker (`/events`)
  - Public Places & Moderated Community Reporting (`/places`)
  - ML Benchmarks, Backtests & Forecasts (`/ml`)
  - Grounded AI Assistant & NL-to-SQL Explorer (`/assistant`)
  - Medallion Data Observatory & CSV/JSON Exports (`/pipeline`)
  - Daily/Weekly/City Briefings (`/reports`)

---

## Repository Structure

```text
airwatch/
├── .github/workflows/        # CI (pytest, ruff, dbt parse, next build) + hourly & daily crons
├── backend/                  # FastAPI application + Dockerfile
├── data_platform/            # Installable Python package (ingestion, quality, ML, AI, Prefect)
│   ├── config/sources.yaml   # Cities, thresholds, and ingestion settings
│   ├── src/airwatch/         # Core modules & `airwatch` CLI
│   └── tests/                # pytest unit & API test suite
├── warehouse_dbt/            # dbt Medallion project (seeds, CPCB NAQI macros, silver & gold models, tests)
├── frontend/                 # Next.js 15 + TypeScript + Tailwind + Leaflet + Recharts + Dockerfile
├── docs/                     # Architecture ADRs (ADR-001 to ADR-006), internship notes, deployment guide
├── docker-compose.yml        # Local PostgreSQL 16 + FastAPI + Next.js stack
├── render.yaml               # Render Web Service deployment blueprint
└── .env.example              # Environment variable template
```

---

## Quickstart (Local or Docker)

### Option A: Docker Compose (Recommended)
```bash
cp .env.example .env
# Edit .env and add OPENAQ_API_KEY (and optional GEMINI_API_KEY)
docker compose up --build -d
```

Initialize the warehouse and run the first full backfill inside the Python environment or backend container:
```bash
docker compose exec backend airwatch init-db
docker compose exec backend airwatch sync-stations
docker compose exec backend airwatch ingest-aq --backfill-days 90
docker compose exec backend airwatch ingest-weather --backfill-days 90
docker compose exec backend airwatch ingest-events
docker compose exec backend airwatch detect-anomalies
docker compose exec backend airwatch dbt build
docker compose exec backend airwatch train-ml
docker compose exec backend airwatch predict-ml
docker compose exec backend airwatch dq-checks
docker compose exec backend airwatch briefing
```
Then open:
- Frontend: `http://localhost:3000`
- FastAPI Docs: `http://localhost:8000/docs`

### Option B: Local Development (Python 3.12 + Node 22)
```bash
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -e "./data_platform[dev]" fastapi "uvicorn[standard]" slowapi

# Configure .env with DATABASE_URL (Supabase/Neon/local Postgres) and OPENAQ_API_KEY
cp .env.example .env

# Run FastAPI backend
cd backend && ../.venv/Scripts/uvicorn.exe app.main:app --reload --port 8000

# Run Next.js frontend
cd frontend && npm install && npm run dev
```

---

## Testing & Verification

```bash
# Python unit, ML leakage, NL-to-SQL security & FastAPI tests
.venv/Scripts/pytest.exe data_platform/tests -v

# Python linting
.venv/Scripts/ruff.exe check --config data_platform/pyproject.toml data_platform backend

# dbt project parsing & SQL validation
.venv/Scripts/dbt.exe parse --project-dir warehouse_dbt --profiles-dir warehouse_dbt

# Frontend lint & production build
npm --prefix frontend run lint
npm --prefix frontend run build
```

---

## Cloud Deployment & Architecture Decisions

- Deployment walkthrough (Supabase/Neon + Render + Vercel + GitHub Actions): [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
- Architecture Decision Records: [`docs/adr/`](docs/adr/) (`ADR-001` through `ADR-006`)
- Original 2nd-year internship context & reflection: [`docs/design_doc.md`](docs/design_doc.md), [`docs/reflection.md`](docs/reflection.md)

## Known Limitations
- **Render free web service** spins down after 15 minutes of inactivity (~40–50s cold start on first request).
- **LLM synthesis:** Without a `GEMINI_API_KEY` or `OPENAI_API_KEY` configured in Render / GitHub Secrets, the AI Assistant and Daily Briefings run in deterministic data-grounded mode (`deterministic_grounded`) using live database records and CPCB/WHO RAG references.
- **NASA POWER** satellite solar radiation carries a 2–5 day processing lag; near-real-time hourly analytics rely on OpenAQ + Open-Meteo + Copernicus CAMS.
