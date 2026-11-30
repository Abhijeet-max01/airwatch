"""NASA EONET v3 GeoJSON client for wildfires and dust/haze hazard events."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

EONET_GEOJSON_URL = "https://eonet.gsfc.nasa.gov/api/v3/events/geojson"


class NasaEonetClient:
    """Fetches wildfire and dust/haze events in GeoJSON format (no API key required)."""

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self._client = httpx.Client(timeout=timeout_seconds)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> NasaEonetClient:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    @retry(
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError)),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1.5, min=2, max=20),
        reraise=True,
    )
    def fetch_events(
        self,
        categories: str = "wildfires,dustHaze",
        days: int = 60,
        status: str = "all",
        limit: int = 300,
    ) -> list[dict[str, Any]]:
        """Fetch recent natural hazard events relevant to atmospheric aerosols."""
        resp = self._client.get(
            EONET_GEOJSON_URL,
            params={
                "category": categories,
                "days": days,
                "status": status,
                "limit": limit,
            },
        )
        resp.raise_for_status()
        features = resp.json().get("features", [])
        events: list[dict[str, Any]] = []
        for feat in features:
            props = feat.get("properties") or {}
            geom = feat.get("geometry") or {}
            coords = geom.get("coordinates")
            if not coords or geom.get("type") != "Point":
                # Handle Polygon centroids or MultiPoint if encountered
                lat, lon = _extract_point(geom)
            else:
                lon, lat = float(coords[0]), float(coords[1])

            if lat is None or lon is None:
                continue

            cats = props.get("categories") or []
            cat_id = cats[0].get("id") if cats else "unknown"
            date_str = props.get("date")
            event_dt = (
                datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                if date_str
                else datetime.now(timezone.utc)
            )
            sources = props.get("sources") or []
            events.append(
                {
                    "event_id": str(props.get("id")),
                    "title": str(props.get("title") or "Unnamed event"),
                    "category": str(cat_id),
                    "status": "closed" if props.get("closed") else "open",
                    "event_date": event_dt,
                    "lat": lat,
                    "lon": lon,
                    "magnitude_value": props.get("magnitudeValue"),
                    "magnitude_unit": props.get("magnitudeUnit"),
                    "source_url": sources[0].get("url") if sources else props.get("link"),
                    "raw_payload": feat,
                }
            )
        return events


def _extract_point(geom: dict[str, Any]) -> tuple[float | None, float | None]:
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if not coords:
        return None, None
    if gtype == "Polygon" and coords[0]:
        ring = coords[0]
        lons = [p[0] for p in ring]
        lats = [p[1] for p in ring]
        return sum(lats) / len(lats), sum(lons) / len(lons)
    return None, None
