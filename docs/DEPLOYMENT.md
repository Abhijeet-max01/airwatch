# AirWatch Cloud Deployment Guide

This guide covers deploying all four AirWatch components cleanly on realistic free/low-cost cloud infrastructure:

| Component | Recommended Host | Notes |
|---|---|---|
| **PostgreSQL Warehouse** | **Supabase** (existing) or **Neon** | Hourly GitHub Actions keeps Supabase active (prevents 7-day auto-pause). Avoid Render Free Postgres (30-day expiry). |
| **Backend (FastAPI)** | **Render** (`render.yaml`) or **Hugging Face Spaces (Docker)** | Render Free Web Service sleeps after 15m idle (~50s cold start). |
| **Frontend (Next.js)** | **Vercel** (Hobby) | Root directory: `frontend`. Set `NEXT_PUBLIC_API_URL` to your deployed FastAPI URL. |
| **Scheduled Pipelines & ML** | **GitHub Actions** | `.github/workflows/pipeline_hourly.yml` & `pipeline_daily.yml`. |

---

## Live Production Endpoints

- **Frontend (Vercel):** https://airwatch-woad.vercel.app/
- **Backend API (Render):** https://airwatch-api-b0m6.onrender.com
- **API Docs (Swagger):** https://airwatch-api-b0m6.onrender.com/docs
- **Health Check:** https://airwatch-api-b0m6.onrender.com/health

---

## Step 1: Database Setup (Supabase or Neon)

1. Copy your PostgreSQL connection string (`DATABASE_URL` or `SUPABASE_DB_URL`).
   - For **Supabase**, use the **Session Pooler** URI (`port 5432` or `6543`) for reliable IPv4/cloud connectivity.
2. Initialize schemas locally or in CI:
   ```bash
   cp .env.example .env
   # Add DATABASE_URL and OPENAQ_API_KEY in .env
   airwatch init-db
   airwatch sync-stations
   airwatch ingest-aq --backfill-days 90
   airwatch ingest-weather --backfill-days 90
   airwatch ingest-events
   airwatch detect-anomalies
   airwatch dbt build
   airwatch train-ml
   airwatch predict-ml
   airwatch dq-checks
   airwatch briefing
   ```

## Step 2: Configure GitHub Repository Secrets

In GitHub → **Settings → Secrets and variables → Actions**, add:
- `DATABASE_URL` (your Supabase/Neon Postgres URI)
- `OPENAQ_API_KEY` (from https://explore.openaq.org/register)
- `GEMINI_API_KEY` (free tier from https://aistudio.google.com/ — optional but recommended for AI synthesis)
- `OPENWEATHER_API_KEY` (optional)

## Step 3: Deploy FastAPI Backend on Render

1. Create a new **Blueprint** or **Web Service** on [Render](https://render.com) connected to `Abhijeet-max01/airwatch` (uses `render.yaml` + `backend/Dockerfile`).
2. Set secret environment variables in Render:
   - `DATABASE_URL`
   - `OPENAQ_API_KEY`
   - `GEMINI_API_KEY`
   - `CORS_ORIGINS` (e.g., `https://your-app.vercel.app`)
3. Verify `GET https://<your-render-service>.onrender.com/health` returns `"database_connected": true`.

## Step 4: Deploy Next.js Frontend on Vercel

1. Import `Abhijeet-max01/airwatch` in [Vercel](https://vercel.com).
2. Set **Root Directory** to `frontend`.
3. Add Environment Variable:
   - `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com`
4. Deploy and verify all routes (`/`, `/map`, `/cities`, `/ml`, `/assistant`, `/pipeline`, `/reports`).
