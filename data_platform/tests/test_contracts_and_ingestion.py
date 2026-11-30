"""Unit tests for data contracts, city spatial resolution, and source parsers."""

from datetime import datetime, timezone

import pytest
from airwatch.config import get_pipeline_config
from airwatch.pipelines.ingest_aq import parse_openaq_hours
from airwatch.pipelines.stations import haversine_km, parse_city_agency
from airwatch.quality.contracts import AQMeasurementContract, WeatherHourlyContract
from airwatch.sources.nasa_power import _clean as clean_nasa_val


def test_aq_contract_preserves_high_sensor_faults_but_rejects_corrupt():
    # ADR-003: high >500 values are preserved in Bronze for auditability
    valid_high = AQMeasurementContract(
        location_id=6967,
        sensor_id=123,
        parameter="pm25",
        ts_utc=datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc),
        value=941.5,
    )
    assert valid_high.value == 941.5

    with pytest.raises(ValueError):
        AQMeasurementContract(
            location_id=6967,
            sensor_id=123,
            parameter="pm25",
            ts_utc=datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc),
            value=-50.0,
        )

    with pytest.raises(ValueError):
        AQMeasurementContract(
            location_id=6967,
            sensor_id=123,
            parameter="pm25",
            ts_utc=datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc),
            value=1_000_000.0,
        )


def test_weather_contract_bounds():
    ok = WeatherHourlyContract(
        city="Delhi",
        ts_utc=datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc),
        temperature_c=24.5,
        humidity_pct=65.0,
        wind_speed_ms=2.8,
        boundary_layer_height_m=420.0,
    )
    assert ok.city == "Delhi"

    with pytest.raises(ValueError):
        WeatherHourlyContract(
            city="Delhi",
            ts_utc=datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc),
            humidity_pct=145.0,
        )


def test_parse_openaq_hours_counts_valid_and_rejected():
    payload = [
        {"period": {"datetimeFrom": {"utc": "2026-11-01T00:00:00Z"}}, "value": 42.3},
        {"period": {"datetimeFrom": {"utc": "2026-11-01T01:00:00Z"}}, "value": -99.0},
        {"bad": "item"},
    ]
    rows, rejected = parse_openaq_hours(8118, 501, "pm25", "µg/m³", payload)
    assert len(rows) == 1
    assert rejected == 2
    assert rows[0][5] == 42.3


def test_city_resolution_uses_spatial_proximity_and_aliases():
    cities_cfg = get_pipeline_config()["cities"]
    city, agency = parse_city_agency(
        "Some Random Station Name Without Comma",
        None,
        28.63,
        77.22,
        cities_cfg,
    )
    assert city == "Delhi"

    city2, agency2 = parse_city_agency(
        "BTM Layout, Bangalore - KSPCB",
        "Bangalore",
        12.91,
        77.61,
        cities_cfg,
    )
    assert city2 == "Bengaluru"
    assert agency2 == "KSPCB"
    assert haversine_km(28.6139, 77.2090, 28.6139, 77.2090) == 0.0


def test_nasa_power_fill_value_cleaned():
    assert clean_nasa_val(-999.0) is None
    assert clean_nasa_val(4.82) == 4.82
