"""FastAPI integration tests verifying endpoints, schemas, and auth guards."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.routers.cities as cities_router  # noqa: E402
import app.routers.overview as overview_router  # noqa: E402
import app.routers.pipeline as pipeline_router  # noqa: E402
from app.main import app  # noqa: E402


def test_health_endpoint_works():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["service"] == "airwatch-api"
    assert "database_connected" in body


def test_overview_and_cities_endpoints_with_mocked_queries(monkeypatch):
    monkeypatch.setattr(
        overview_router,
        "fetch_all",
        lambda sql, params=None: [
            {
                "city": "Delhi",
                "state": "Delhi NCR",
                "region": "Indo-Gangetic Plain",
                "avg_pm25": 112.4,
                "peak_pm25": 240.0,
                "avg_aqi": 275,
                "dominant_aqi_category": "Poor",
                "pct_days_above_naaqs": 88.0,
                "population_exposure_index": 398.1,
                "usable_stations": 3,
                "total_stations": 4,
                "avg_station_reliability": 91.2,
                "pollution_rank": 1,
                "pm25": 112.4,
                "alert_id": 1,
                "severity": "warning",
                "title": "Delhi exceeds India 24h NAAQS",
                "explanation": "PM2.5 is 112.4 ug/m3",
                "created_at": "2026-11-29T12:00:00Z",
            }
        ],
    )
    monkeypatch.setattr(
        overview_router,
        "fetch_one",
        lambda sql, params=None: {
            "latest_aq_utc": "2026-11-29T12:00:00Z",
            "total_hourly_rows": 1440,
            "cities_active": 10,
            "report_id": "r1",
            "title": "Briefing",
            "summary_markdown": "Test briefing",
            "provider": "deterministic_grounded",
            "created_at": "2026-11-29T12:00:00Z",
        },
    )

    client = TestClient(app)
    resp = client.get("/api/v1/overview")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kpis"]["cities_monitored"] == 1
    assert data["leaderboard"][0]["city"] == "Delhi"

    monkeypatch.setattr(cities_router, "fetch_one", lambda sql, params=None: None)
    not_found = client.get("/api/v1/cities/Atlantis")
    assert not_found.status_code == 404


def test_pipeline_trigger_requires_admin_key(monkeypatch):
    monkeypatch.setattr(pipeline_router, "run_quality_checks", lambda: [])
    client = TestClient(app)

    unauth = client.post("/api/v1/pipeline/trigger", json={"job": "dq-checks"})
    assert unauth.status_code == 401

    auth = client.post(
        "/api/v1/pipeline/trigger",
        headers={"X-Admin-Key": "dev-admin-key-change-me"},
        json={"job": "dq-checks"},
    )
    assert auth.status_code == 200
    assert auth.json()["status"] == "queued"
