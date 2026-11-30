"""Open-Meteo Weather, Elevation, and Copernicus CAMS Air Quality client (zero-key)."""

from __future__ import annotations

from datetime import date
from typing import Any

import httpx
from airwatch.logging_utils import setup_logging
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

logger = setup_logging("airwatch.sources.open_meteo")

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
CAMS_AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"


class OpenMeteoClient:
    """Client for Open-Meteo meteorological, PBLH, elevation, and CAMS air quality APIs."""

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self._client = httpx.Client(timeout=timeout_seconds)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> OpenMeteoClient:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    @retry(
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError)),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1.5, min=2, max=20),
        reraise=True,
    )
    def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()

    def fetch_weather_hourly(
        self,
        lat: float,
        lon: float,
        past_days: int = 90,
        forecast_days: int = 3,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch hourly meteorology including boundary layer height (UTC timestamps)."""
        params: dict[str, Any] = {
            "latitude": lat,
            "longitude": lon,
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "wind_speed_10m",
                    "wind_direction_10m",
                    "pressure_msl",
                    "precipitation",
                    "boundary_layer_height",
                    "weather_code",
                ]
            ),
            "wind_speed_unit": "ms",
            "timezone": "UTC",
        }
        if start_date and end_date:
            params["start_date"] = start_date.isoformat()
            params["end_date"] = end_date.isoformat()
        else:
            params["past_days"] = min(max(past_days, 0), 92)
            params["forecast_days"] = min(max(forecast_days, 0), 7)

        payload = self._get_json(WEATHER_URL, params)
        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])
        rows: list[dict[str, Any]] = []
        for idx, ts in enumerate(times):
            rows.append(
                {
                    "ts_utc": f"{ts}:00+00:00" if len(ts) == 16 else ts,
                    "temperature_c": _at(hourly.get("temperature_2m"), idx),
                    "humidity_pct": _at(hourly.get("relative_humidity_2m"), idx),
                    "wind_speed_ms": _at(hourly.get("wind_speed_10m"), idx),
                    "wind_direction_deg": _at(hourly.get("wind_direction_10m"), idx),
                    "pressure_msl_hpa": _at(hourly.get("pressure_msl"), idx),
                    "precipitation_mm": _at(hourly.get("precipitation"), idx),
                    "boundary_layer_height_m": _at(hourly.get("boundary_layer_height"), idx),
                    "weather_code": _at(hourly.get("weather_code"), idx),
                }
            )
        return rows

    def fetch_cams_air_quality(
        self,
        lat: float,
        lon: float,
        past_days: int = 90,
        forecast_days: int = 3,
    ) -> list[dict[str, Any]]:
        """Fetch hourly Copernicus CAMS air quality & dust concentration (UTC)."""
        params = {
            "latitude": lat,
            "longitude": lon,
            "hourly": ",".join(
                ["pm2_5", "pm10", "nitrogen_dioxide", "ozone", "dust", "uv_index"]
            ),
            "past_days": min(max(past_days, 0), 92),
            "forecast_days": min(max(forecast_days, 0), 7),
            "timezone": "UTC",
        }
        payload = self._get_json(CAMS_AQ_URL, params)
        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])
        rows: list[dict[str, Any]] = []
        for idx, ts in enumerate(times):
            rows.append(
                {
                    "ts_utc": f"{ts}:00+00:00" if len(ts) == 16 else ts,
                    "pm25_ugm3": _at(hourly.get("pm2_5"), idx),
                    "pm10_ugm3": _at(hourly.get("pm10"), idx),
                    "no2_ugm3": _at(hourly.get("nitrogen_dioxide"), idx),
                    "o3_ugm3": _at(hourly.get("ozone"), idx),
                    "dust_ugm3": _at(hourly.get("dust"), idx),
                    "uv_index": _at(hourly.get("uv_index"), idx),
                }
            )
        return rows

    def fetch_elevations(self, coords: list[tuple[float, float]]) -> list[float | None]:
        """Fetch terrain elevation (meters) for a batch of (lat, lon) points."""
        if not coords:
            return []
        elevations: list[float | None] = []
        for i in range(0, len(coords), 100):
            chunk = coords[i : i + 100]
            payload = self._get_json(
                ELEVATION_URL,
                {
                    "latitude": ",".join(f"{lat:.5f}" for lat, _ in chunk),
                    "longitude": ",".join(f"{lon:.5f}" for _, lon in chunk),
                },
            )
            vals = payload.get("elevation", [])
            elevations.extend(vals if len(vals) == len(chunk) else [None] * len(chunk))
        return elevations


def _at(seq: list[Any] | None, idx: int) -> Any:
    if not seq or idx >= len(seq):
        return None
    return seq[idx]
