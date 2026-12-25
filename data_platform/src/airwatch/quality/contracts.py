"""Pydantic ingestion data contracts & schema validators for Bronze ingestion."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AQMeasurementContract(BaseModel):
    """Validates an incoming hourly pollutant measurement before Bronze insertion."""

    location_id: int = Field(gt=0)
    sensor_id: int = Field(gt=0)
    parameter: Literal["pm25", "pm10", "no2", "o3"]
    unit: str = Field(default="µg/m³", min_length=1)
    ts_utc: datetime
    value: float

    @field_validator("value")
    @classmethod
    def check_finite_non_extreme(cls, v: float) -> float:
        # Preserve suspicious high values (e.g. >500) in Bronze per ADR-003,
        # but reject NaN/Inf or physically impossible negative/1e6 overflow values.
        if v != v or abs(v) > 100_000:
            raise ValueError(f"Unparseable/corrupt sensor value: {v}")
        if v < -5.0:
            raise ValueError(f"Invalid negative pollutant value: {v}")
        return float(v)


class WeatherHourlyContract(BaseModel):
    """Validates an hourly meteorology record."""

    city: str = Field(min_length=2)
    ts_utc: datetime
    source: str = Field(default="open_meteo")
    is_forecast: bool = Field(default=False)
    temperature_c: float | None = Field(default=None, ge=-60.0, le=65.0)
    apparent_temperature_c: float | None = Field(default=None, ge=-70.0, le=75.0)
    humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    precipitation_prob_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    wind_speed_ms: float | None = Field(default=None, ge=0.0, le=150.0)
    wind_direction_deg: float | None = Field(default=None, ge=0.0, le=360.0)
    pressure_msl_hpa: float | None = Field(default=None, ge=850.0, le=1090.0)
    precipitation_mm: float | None = Field(default=None, ge=0.0, le=1000.0)
    cloud_cover_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    visibility_m: float | None = Field(default=None, ge=0.0, le=200_000.0)
    boundary_layer_height_m: float | None = Field(default=None, ge=0.0, le=10_000.0)
    uv_index: float | None = Field(default=None, ge=0.0, le=25.0)
    weather_code: int | None = None
