"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { ErrorPanel, LoadingPanel } from "@/components/StateViews";
import type {
  MapCityPoint,
  MapEventPoint,
  MapStationPoint,
} from "@/components/LeafletMap";

const LeafletMap = dynamic(
  () => import("@/components/LeafletMap").then((m) => m.LeafletMap),
  { ssr: false, loading: () => <LoadingPanel label="Initializing spatial canvas..." /> }
);

interface MapResponse {
  cities: MapCityPoint[];
  stations: MapStationPoint[];
  events: MapEventPoint[];
}

export default function SpatialMapPage() {
  const [data, setData] = useState<MapResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCities, setShowCities] = useState(true);
  const [showStations, setShowStations] = useState(true);
  const [showEvents, setShowEvents] = useState(true);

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
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Geospatial Environmental Map
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Interactive city AQI overlays, individual government sensor health, and NASA EONET wildfire &amp; dust events.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          <button
            onClick={() => setShowCities((v) => !v)}
            className={`rounded-lg border px-3 py-1.5 font-medium ${
              showCities
                ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                : "border-[#1e2d44] bg-[#0d1522] text-slate-400"
            }`}
          >
            Cities ({data.cities.length})
          </button>
          <button
            onClick={() => setShowStations((v) => !v)}
            className={`rounded-lg border px-3 py-1.5 font-medium ${
              showStations
                ? "border-sky-500/40 bg-sky-500/15 text-sky-300"
                : "border-[#1e2d44] bg-[#0d1522] text-slate-400"
            }`}
          >
            Ground Sensors ({data.stations.length})
          </button>
          <button
            onClick={() => setShowEvents((v) => !v)}
            className={`rounded-lg border px-3 py-1.5 font-medium ${
              showEvents
                ? "border-orange-500/40 bg-orange-500/15 text-orange-300"
                : "border-[#1e2d44] bg-[#0d1522] text-slate-400"
            }`}
          >
            NASA EONET Events ({data.events.length})
          </button>
        </div>
      </header>

      <LeafletMap
        cities={data.cities}
        stations={data.stations}
        events={data.events}
        showCities={showCities}
        showStations={showStations}
        showEvents={showEvents}
      />

      <div className="flex flex-wrap items-center gap-5 rounded-xl border border-[#1e2d44] bg-[#0d1522] px-4 py-3 text-xs text-slate-400">
        <span className="font-semibold text-slate-200">Legend:</span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" /> Good / Satisfactory
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Moderate / Poor
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-500" /> Very Poor / Frozen Sensor
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-sky-400" /> Usable Sensor
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-orange-400" /> Wildfire / Dust Event
        </span>
      </div>
    </div>
  );
}
