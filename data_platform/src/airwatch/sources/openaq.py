"""OpenAQ v3 API client with rate-limit compliance, retries, and multi-pollutant support."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import httpx
from airwatch.logging_utils import setup_logging
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

logger = setup_logging("airwatch.sources.openaq")

OPENAQ_BASE_URL = "https://api.openaq.org/v3"
TARGET_PARAMETERS = {"pm25", "pm10", "no2", "o3"}


class RateLimitError(Exception):
    """Raised when OpenAQ returns HTTP 429 so tenacity backs off cleanly."""


class OpenAQClient:
    """HTTP client for OpenAQ v3 locations and sensor hourly measurements."""

    def __init__(
        self,
        api_key: str,
        pause_seconds: float = 1.1,
        timeout_seconds: float = 30.0,
    ) -> None:
        if not api_key:
            raise ValueError("OPENAQ_API_KEY is required to query OpenAQ v3.")
        self.pause_seconds = pause_seconds
        self._client = httpx.Client(
            base_url=OPENAQ_BASE_URL,
            headers={"X-API-Key": api_key, "Accept": "application/json"},
            timeout=timeout_seconds,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> OpenAQClient:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    @retry(
        retry=retry_if_exception_type((httpx.RequestError, RateLimitError, httpx.HTTPStatusError)),
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, min=4, max=60),
        reraise=True,
    )
    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        time.sleep(self.pause_seconds)
        resp = self._client.get(path, params=params)
        if resp.status_code == 429:
            reset_after = resp.headers.get("x-ratelimit-reset", "60")
            logger.warning("OpenAQ rate limit hit (reset=%ss). Backing off...", reset_after)
            time.sleep(min(int(float(reset_after)) if reset_after.isdigit() else 60, 65))
            raise RateLimitError("HTTP 429 from OpenAQ")
        if resp.status_code >= 500:
            resp.raise_for_status()
        if resp.status_code == 401:
            raise PermissionError("OpenAQ returned 401 Unauthorized — verify OPENAQ_API_KEY.")
        if resp.status_code != 200:
            logger.warning("OpenAQ %s returned %s: %s", path, resp.status_code, resp.text[:200])
            return {"results": []}
        return resp.json()

    def list_indian_locations(self, limit: int = 1000) -> list[dict[str, Any]]:
        """Paginate through all OpenAQ v3 locations in India (ISO='IN')."""
        locations: list[dict[str, Any]] = []
        page = 1
        while True:
            payload = self._get(
                "/locations",
                {"iso": "IN", "limit": limit, "page": page},
            )
            batch = payload.get("results", [])
            locations.extend(batch)
            logger.info("OpenAQ India locations page=%d fetched=%d", page, len(batch))
            if len(batch) < limit:
                break
            page += 1
        return locations

    def fetch_sensor_hours(
        self,
        sensor_id: int,
        start_utc: datetime,
        end_utc: datetime,
        page_size: int = 1000,
    ) -> list[dict[str, Any]]:
        """Download hourly aggregated readings for a single OpenAQ sensor ID."""
        rows: list[dict[str, Any]] = []
        page = 1
        while True:
            payload = self._get(
                f"/sensors/{sensor_id}/hours",
                {
                    "datetime_from": start_utc.isoformat(),
                    "datetime_to": end_utc.isoformat(),
                    "limit": page_size,
                    "page": page,
                },
            )
            batch = payload.get("results", [])
            rows.extend(batch)
            if len(batch) < page_size:
                break
            page += 1
        return rows
