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


def test_new_intelligence_endpoints_with_mocked_queries(monkeypatch):
    import app.routers.community as community_router
    import app.routers.compare as compare_router
    import app.routers.events as events_router
    import app.routers.investigate as investigate_router
    import app.routers.planner as planner_router
    import app.routers.weather as weather_router

    monkeypatch.setattr(
        weather_router,
        "fetch_all",
        lambda sql, params=None: [
            {
                "city": "Delhi",
                "state": "Delhi NCR",
                "region": "Indo-Gangetic Plain",
                "lat": 28.61,
                "lon": 77.21,
                "ts_ist": "2026-12-25T10:00:00+05:30",
                "source": "open_meteo",
                "temperature_c": 18.2,
                "apparent_temperature_c": 17.5,
                "humidity_pct": 64.0,
                "precipitation_prob_pct": 5.0,
                "wind_speed_ms": 2.1,
                "wind_direction_deg": 295.0,
                "pressure_msl_hpa": 1016.0,
                "precipitation_mm": 0.0,
                "cloud_cover_pct": 15.0,
                "visibility_m": 2400.0,
                "uv_index": 3.2,
                "weather_code": 1,
                "boundary_layer_height_m": 320.0,
                "pm25": 118.0,
                "aqi_value": 293,
                "aqi_category": "Poor",
                "ventilation_index": 672.0,
            }
        ],
    )
    monkeypatch.setattr(
        investigate_router,
        "fetch_one",
        lambda sql, params=None: {"city": "Delhi", "max_d": None, "min_d": None},
    )
    monkeypatch.setattr(investigate_router, "fetch_all", lambda sql, params=None: [])
    monkeypatch.setattr(events_router, "fetch_all", lambda sql, params=None: [])
    monkeypatch.setattr(
        planner_router,
        "fetch_one",
        lambda sql, params=None: {"city": "Delhi", "pm25": 85.0},
    )
    monkeypatch.setattr(planner_router, "fetch_all", lambda sql, params=None: [])
    monkeypatch.setattr(compare_router, "fetch_all", lambda sql, params=None: [])
    monkeypatch.setattr(community_router, "fetch_all", lambda sql, params=None: [])

    client = TestClient(app)

    w = client.get("/api/v1/weather")
    assert w.status_code == 200
    assert w.json()["cities"][0]["wind_cardinal"] == "NW"

    inv = client.get("/api/v1/investigate?city=Delhi")
    assert inv.status_code == 200
    assert inv.json()["city"] == "Delhi"

    ev = client.get("/api/v1/events")
    assert ev.status_code == 200
    assert "methodology_note" in ev.json()

    pl = client.get("/api/v1/planner?city=Delhi&activity=running")
    assert pl.status_code == 200
    assert pl.json()["city"] == "Delhi"

    cmp_res = client.get("/api/v1/compare?cities=Delhi,Mumbai&days=30")
    assert cmp_res.status_code == 200
    assert cmp_res.json()["cities_requested"] == ["Delhi", "Mumbai"]

    d_res = client.get("/api/v1/export/dictionary")
    assert d_res.status_code == 200
    assert len(d_res.json()["fields"]) >= 5

    loc_res = client.get("/api/v1/locations")
    assert loc_res.status_code == 200
    assert "disclosure" in loc_res.json()

    com_res = client.get("/api/v1/community")
    assert com_res.status_code == 200
    assert "disclaimer" in com_res.json()
