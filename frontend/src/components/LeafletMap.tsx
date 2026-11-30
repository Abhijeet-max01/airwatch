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
  wind_speed_ms: number | null;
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

export function LeafletMap({
  cities,
  stations,
  events,
  showCities,
  showStations,
  showEvents,
}: {
  cities: MapCityPoint[];
  stations: MapStationPoint[];
  events: MapEventPoint[];
  showCities: boolean;
  showStations: boolean;
  showEvents: boolean;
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

    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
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
        const style = getAqiStyle(c.aqi_category);
        L.circleMarker([c.lat, c.lon], {
          radius: 12,
          color: style.hex,
          fillColor: style.hex,
          fillOpacity: 0.45,
          weight: 2,
        })
          .bindPopup(
            `<div style="font-family:sans-serif;min-width:180px;">
              <strong>${c.city}</strong> (${c.state})<br/>
              PM2.5: <b>${c.pm25 ?? "—"} µg/m³</b><br/>
              NAQI: <b>${c.aqi_value ?? "—"}</b> (${c.aqi_category ?? "N/A"})<br/>
              Wind: ${c.wind_speed_ms ?? "—"} m/s | PBLH: ${c.boundary_layer_height_m ?? "—"} m<br/>
              CAMS Satellite PM2.5: ${c.cams_pm25 ?? "—"} µg/m³
            </div>`
          )
          .addTo(group);
      }
    }

    if (showStations) {
      for (const s of stations) {
        const usable = s.is_usable !== false;
        const color = usable ? "#38bdf8" : "#f43f5e";
        L.circleMarker([s.lat, s.lon], {
          radius: 5,
          color,
          fillColor: color,
          fillOpacity: 0.85,
          weight: 1.5,
        })
          .bindPopup(
            `<div style="font-family:sans-serif;min-width:190px;">
              <strong>${s.name}</strong><br/>
              City: ${s.city ?? "Unknown"} (${s.agency ?? "OpenAQ"})<br/>
              Reliability: <b>${s.reliability_score ?? "—"}%</b><br/>
              Status: <b>${s.quality_note ?? (usable ? "ok" : "excluded")}</b>
            </div>`
          )
          .addTo(group);
      }
    }

    if (showEvents) {
      for (const ev of events) {
        const color = ev.category === "wildfires" ? "#fb923c" : "#eab308";
        L.circleMarker([ev.lat, ev.lon], {
          radius: 8,
          color,
          fillColor: color,
          fillOpacity: 0.7,
          weight: 2,
          dashArray: "3 3",
        })
          .bindPopup(
            `<div style="font-family:sans-serif;min-width:200px;">
              <strong>${ev.title}</strong><br/>
              Type: ${ev.category}<br/>
              Nearest City: ${ev.nearest_city} (${ev.distance_km} km)<br/>
              Next-day PM2.5 delta: ${ev.next_day_pm25_delta ?? "—"} µg/m³
            </div>`
          )
          .addTo(group);
      }
    }
  }, [cities, stations, events, showCities, showStations, showEvents]);

  return (
    <div
      ref={containerRef}
      className="h-[540px] w-full rounded-xl border border-[#1e2d44]"
    />
  );
}
