"""AirWatch FastAPI Application Entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from airwatch.config import get_settings
from airwatch.db import close_pool, fetch_one
from airwatch.logging_utils import setup_logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.routers import (
    ai,
    cities,
    community,
    compare,
    events,
    investigate,
    ml,
    overview,
    pipeline,
    planner,
    weather,
)
from app.routers import map as map_router

logger = setup_logging("airwatch.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("AirWatch API starting up...")
    yield
    close_pool()
    logger.info("AirWatch API shutdown complete.")


settings = get_settings()
app = FastAPI(
    title="AirWatch Environmental Intelligence API",
    version="2.0.0",
    description=(
        "Production REST API powering the AirWatch Medallion Data Engineering, "
        "ML Forecasting, Geospatial Analytics, and Grounded AI Platform."
    ),
    lifespan=lifespan,
)

app.state.limiter = ai.limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(overview.router)
app.include_router(cities.router)
app.include_router(weather.router)
app.include_router(investigate.router)
app.include_router(events.router)
app.include_router(planner.router)
app.include_router(compare.router)
app.include_router(community.router)
app.include_router(map_router.router)
app.include_router(ml.router)
app.include_router(pipeline.router)
app.include_router(ai.router)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, Any]:
    """Verify API process health and PostgreSQL connectivity."""
    db_ok = False
    db_error = None
    if settings.has_database_url:
        try:
            row = fetch_one("SELECT 1 AS ok")
            db_ok = bool(row and row["ok"] == 1)
        except Exception as exc:
            db_error = str(exc)
    else:
        db_error = "DATABASE_URL not configured"

    return {
        "status": "healthy" if db_ok else "degraded",
        "service": "airwatch-api",
        "version": "2.0.0",
        "database_connected": db_ok,
        "database_error": db_error,
    }
