"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { ErrorPanel, LoadingPanel } from "@/components/StateViews";
import type {
  MapCityPoint,
  MapEventPoint,
  MapSensitivePoint,
  MapStationPoint,
} from "@/components/LeafletMap";

const LeafletMap = dynamic(
  () => import("@/components/LeafletMap").then((m) => m.LeafletMap),
  { ssr: false, loading: () => <LoadingPanel label="Loading interactive map..." /> }
);

interface MapResponse {
  cities: MapCityPoint[];
  stations: MapStationPoint[];
  events: MapEventPoint[];
  sensitive_locations: MapSensitivePoint[];
}

export default function SpatialMapPage() {
  const [data, setData] = useState<MapResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cityMode, setCityMode] = useState<"aqi" | "weather">("aqi");
  const [showCities, setShowCities] = useState(true);
  const [showStations, setShowStations] = useState(true);
  const [showEvents, setShowEvents] = useState(true);
  const [showPlaces, setShowPlaces] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<MapResponse>("/api/v1/map");
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load spatial map layers");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingPanel label="Loading geospatial layers..." />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return null;

  return (
    <div className="space-y-5">
      <header className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Interactive Environmental &amp; Weather Map
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Toggle air-quality and temperature overlays, inspect individual sensor reliability, NASA EONET hazards, and public institutions.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-0.5">
            <button
              onClick={() => setCityMode("aqi")}
              className={`rounded-lg px-2.5 py-1 font-semibold ${
                cityMode === "aqi" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"
              }`}
            >
              Air Quality View
            </button>
            <button
              onClick={() => setCityMode("weather")}
              className={`rounded-lg px-2.5 py-1 font-semibold ${
                cityMode === "weather" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"
              }`}
            >
              Temperature View
            </button>
          </div>

          <button
            onClick={() => setShowCities((v) => !v)}
            className={`rounded-xl border px-3 py-1.5 font-semibold ${
              showCities ? "border-teal-300 bg-teal-50 text-teal-800" : "border-slate-200 bg-white text-slate-500"
            }`}
          >
            Cities ({data.cities.length})
          </button>
          <button
            onClick={() => setShowStations((v) => !v)}
            className={`rounded-xl border px-3 py-1.5 font-semibold ${
              showStations ? "border-sky-300 bg-sky-50 text-sky-800" : "border-slate-200 bg-white text-slate-500"
            }`}
          >
            Sensors ({data.stations.length})
          </button>
          <button
            onClick={() => setShowEvents((v) => !v)}
            className={`rounded-xl border px-3 py-1.5 font-semibold ${
              showEvents ? "border-orange-300 bg-orange-50 text-orange-800" : "border-slate-200 bg-white text-slate-500"
            }`}
          >
            Events ({data.events.length})
          </button>
          <button
            onClick={() => setShowPlaces((v) => !v)}
            className={`rounded-xl border px-3 py-1.5 font-semibold ${
              showPlaces ? "border-indigo-300 bg-indigo-50 text-indigo-800" : "border-slate-200 bg-white text-slate-500"
            }`}
          >
            Public Places ({data.sensitive_locations?.length ?? 0})
          </button>
        </div>
      </header>

      <LeafletMap
        cities={data.cities}
        stations={data.stations}
        events={data.events}
        places={data.sensitive_locations || []}
        cityMode={cityMode}
        showCities={showCities}
        showStations={showStations}
        showEvents={showEvents}
        showPlaces={showPlaces}
      />

      <div className="flex flex-wrap items-center gap-5 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600 shadow-xs">
        <span className="font-semibold text-slate-900">Legend:</span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-teal-700" /> Good / Satisfactory
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-amber-600" /> Moderate / Poor
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-700" /> Very Poor / Excluded Sensor
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-sky-700" /> Operational Station
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-orange-600" /> Wildfire / Dust Event
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-indigo-500" /> School / Hospital / Park
        </span>
      </div>
    </div>
  );
}
