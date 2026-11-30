"""NASA POWER Daily Solar Radiation & Surface Meteorology client (no API key)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

NASA_POWER_DAILY_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
FILL_VALUE = -999.0


class NasaPowerClient:
    """Fetches daily satellite solar irradiance and meteorology from NASA POWER."""

    def __init__(self, timeout_seconds: float = 45.0) -> None:
        self._client = httpx.Client(timeout=timeout_seconds)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> NasaPowerClient:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    @retry(
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError)),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=2, min=3, max=25),
        reraise=True,
    )
    def fetch_daily(
        self,
        lat: float,
        lon: float,
        start_date: date,
        end_date: date,
    ) -> list[dict[str, Any]]:
        """Fetch daily solar irradiance and meteorological parameters."""
        params = {
            "parameters": "ALLSKY_SFC_SW_DWN,CLRSKY_SFC_SW_DWN,T2M,RH2M,WS10M,PRECTOTCORR",
            "community": "RE",
            "longitude": round(lon, 4),
            "latitude": round(lat, 4),
            "start": start_date.strftime("%Y%m%d"),
            "end": end_date.strftime("%Y%m%d"),
            "format": "JSON",
        }
        resp = self._client.get(NASA_POWER_DAILY_URL, params=params)
        resp.raise_for_status()
        param_map = resp.json().get("properties", {}).get("parameter", {})

        all_sky = param_map.get("ALLSKY_SFC_SW_DWN", {})
        clr_sky = param_map.get("CLRSKY_SFC_SW_DWN", {})
        t2m = param_map.get("T2M", {})
        rh2m = param_map.get("RH2M", {})
        ws10m = param_map.get("WS10M", {})
        precip = param_map.get("PRECTOTCORR", {})

        rows: list[dict[str, Any]] = []
        for yyyymmdd in sorted(all_sky.keys()):
            obs_date = datetime.strptime(yyyymmdd, "%Y%m%d").date()
            row = {
                "obs_date": obs_date,
                "solar_radiation_kwh_m2": _clean(all_sky.get(yyyymmdd)),
                "clear_sky_rad_kwh_m2": _clean(clr_sky.get(yyyymmdd)),
                "temp_2m_c": _clean(t2m.get(yyyymmdd)),
                "rh_2m_pct": _clean(rh2m.get(yyyymmdd)),
                "wind_10m_ms": _clean(ws10m.get(yyyymmdd)),
                "precip_mm": _clean(precip.get(yyyymmdd)),
            }
            if any(
                row[k] is not None
                for k in ("solar_radiation_kwh_m2", "temp_2m_c", "rh_2m_pct", "wind_10m_ms")
            ):
                rows.append(row)
        return rows


def _clean(val: Any) -> float | None:
    if val is None:
        return None
    fval = float(val)
    if fval <= -900.0:
        return None
    return fval
