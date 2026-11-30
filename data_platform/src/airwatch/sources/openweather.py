"""Optional OpenWeather current-weather cross-validation client."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx

OPENWEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"


class OpenWeatherClient:
    """Fetches current weather observations when OPENWEATHER_API_KEY is configured."""

    def __init__(self, api_key: str, timeout_seconds: float = 20.0) -> None:
        self.api_key = api_key
        self._client = httpx.Client(timeout=timeout_seconds)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> OpenWeatherClient:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def fetch_current(self, lat: float, lon: float) -> dict[str, Any] | None:
        resp = self._client.get(
            OPENWEATHER_URL,
            params={"lat": lat, "lon": lon, "appid": self.api_key, "units": "metric"},
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        dt_utc = datetime.fromtimestamp(int(data["dt"]), tz=timezone.utc).replace(
            minute=0, second=0, microsecond=0
        )
        return {
            "ts_utc": dt_utc,
            "temperature_c": data.get("main", {}).get("temp"),
            "humidity_pct": data.get("main", {}).get("humidity"),
            "wind_speed_ms": data.get("wind", {}).get("speed"),
            "wind_direction_deg": data.get("wind", {}).get("deg"),
            "pressure_msl_hpa": data.get("main", {}).get("pressure"),
            "precipitation_mm": (data.get("rain") or {}).get("1h", 0.0),
            "boundary_layer_height_m": None,
            "weather_code": (data.get("weather") or [{}])[0].get("id"),
        }
