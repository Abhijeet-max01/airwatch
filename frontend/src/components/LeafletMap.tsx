"use client";

import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { getAqiStyle } from "@/lib/aqi";

export interface MapCityPoint {
  city: string;
  state: string;
  lat: number;
  lon: number;
  pm25: number | null;
  aqi_value: number | null;
  aqi_category: string | null;
  is_official_naqi?: boolean | null;
  temperature_c?: number | null;
  apparent_temperature_c?: number | null;
  humidity_pct?: number | null;
  wind_speed_ms: number | null;
  wind_direction_deg?: number | null;
  precipitation_mm?: number | null;
  cloud_cover_pct?: number | null;
  visibility_m?: number | null;
  boundary_layer_height_m: number | null;
  cams_pm25: number | null;
}

export interface MapStationPoint {
  location_id: number;
  name: string;
  city: string | null;
  agency: string | null;
  lat: number;
  lon: number;
  is_usable: boolean | null;
  reliability_score: number | null;
  quality_note: string | null;
  latest_pm25?: number | null;
  latest_reading_utc?: string | null;
}

export interface MapEventPoint {
  event_id: string;
  title: string;
  category: string;
  lat: number;
  lon: number;
  nearest_city: string;
  distance_km: number;
  next_day_pm25_delta: number | null;
}

export interface MapSensitivePoint {
  location_key: string;
  name: string;
  category: string;
  city: string;
  lat: number;
  lon: number;
  notes?: string | null;
}

export function LeafletMap({
  cities,
  stations,
  events,
  places,
  cityMode,
  showCities,
  showStations,
  showEvents,
  showPlaces,
}: {
  cities: MapCityPoint[];
  stations: MapStationPoint[];
  events: MapEventPoint[];
  places: MapSensitivePoint[];
  cityMode: "aqi" | "weather";
  showCities: boolean;
  showStations: boolean;
  showEvents: boolean;
  showPlaces: boolean;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [22.5, 79.0],
      zoom: 5,
      zoomControl: true,
    });

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();

    if (showCities) {
      for (const c of cities) {
        let color = getAqiStyle(c.aqi_category).hex;
        if (cityMode === "weather") {
          const t = c.temperature_c ?? 24;
          color = t >= 34 ? "#c2410c" : t >= 25 ? "#d97706" : t >= 15 ? "#0284c7" : "#4f46e5";
        }
        const visKm =
          c.visibility_m !== null && c.visibility_m !== undefined
            ? `${(c.visibility_m / 1000).toFixed(1)} km`
            : "—";
        L.circleMarker([c.lat, c.lon], {
          radius: 13,
          color,
          fillColor: color,
          fillOpacity: 0.42,
          weight: 2.5,
        })
          .bindPopup(
            `<div style="font-family:sans-serif;min-width:210px;line-height:1.45;">
              <strong style="font-size:13px;">${c.city}</strong> (${c.state})<br/>
              Fine particles (PM2.5): <b>${c.pm25 ?? "—"} µg/m³</b><br/>
              ${c.is_official_naqi ? "CPCB NAQI" : "Est. AQI"}: <b>${c.aqi_value ?? "—"}</b> (${c.aqi_category ?? "N/A"})<br/>
              Temp: <b>${c.temperature_c ?? "—"}°C</b> (Feels like ${c.apparent_temperature_c ?? "—"}°C)<br/>
              Wind: ${c.wind_speed_ms ?? "—"} m/s · Rain: ${c.precipitation_mm ?? 0} mm · Vis: ${visKm}<br/>
              Mixing height: ${c.boundary_layer_height_m ?? "—"} m · Satellite CAMS: ${c.cams_pm25 ?? "—"} µg/m³<br/>
              <a href="/cities/${encodeURIComponent(c.city)}" style="color:#0f766e;font-weight:600;">Open City Profile →</a>
            </div>`
          )
          .addTo(group);
      }
    }

    if (showStations) {
      for (const s of stations) {
        const usable = s.is_usable !== false;
        const color = usable ? "#0369a1" : "#be123c";
        L.circleMarker([s.lat, s.lon], {
          radius: 5.5,
          color,
          fillColor: color,
          fillOpacity: 0.85,
          weight: 1.5,
        })
          .bindPopup(
            `<div style="font-family:sans-serif;min-width:205px;line-height:1.45;">
              <strong>${s.name}</strong><br/>
              City: ${s.city ?? "Unknown"} (${s.agency ?? "OpenAQ"})<br/>
              Latest PM2.5: <b>${s.latest_pm25 !== null && s.latest_pm25 !== undefined ? `${s.latest_pm25} µg/m³` : "—"}</b><br/>
              Last reading: ${s.latest_reading_utc ? new Date(s.latest_reading_utc).toLocaleString("en-IN") : "—"}<br/>
              Reliability: <b>${s.reliability_score ?? "—"}%</b> (${s.quality_note ?? (usable ? "ok" : "excluded")})
            </div>`
          )
          .addTo(group);
      }
    }

    if (showEvents) {
      for (const ev of events) {
        const color = ev.category === "wildfires" ? "#ea580c" : "#ca8a04";
        L.circleMarker([ev.lat, ev.lon], {
          radius: 9,
          color,
          fillColor: color,
          fillOpacity: 0.72,
          weight: 2,
          dashArray: "3 3",
        })
          .bindPopup(
            `<div style="font-family:sans-serif;min-width:205px;line-height:1.45;">
              <strong>${ev.title}</strong><br/>
              Type: ${ev.category}<br/>
              Nearest City: ${ev.nearest_city} (${ev.distance_km} km)<br/>
              Next-day PM2.5 change: ${ev.next_day_pm25_delta ?? "—"} µg/m³
            </div>`
          )
          .addTo(group);
      }
    }

    if (showPlaces) {
      for (const p of places) {
        L.circleMarker([p.lat, p.lon], {
          radius: 6,
          color: "#4f46e5",
          fillColor: "#818cf8",
          fillOpacity: 0.9,
          weight: 2,
        })
          .bindPopup(
            `<div style="font-family:sans-serif;min-width:190px;line-height:1.45;">
              <strong>${p.name}</strong><br/>
              Category: ${p.category} (${p.city})<br/>
              ${p.notes || ""}
            </div>`
          )
          .addTo(group);
      }
    }
  }, [cities, stations, events, places, cityMode, showCities, showStations, showEvents, showPlaces]);

  return (
    <div
      ref={containerRef}
      className="h-[560px] w-full rounded-2xl border border-slate-200 shadow-xs"
    />
  );
}
