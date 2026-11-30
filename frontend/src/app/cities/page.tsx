"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { AqiBadge } from "@/components/AqiBadge";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface CityListItem {
  city: string;
  state: string;
  region: string;
  population_millions: number;
  elevation_m: number | null;
  avg_pm25: number | null;
  avg_aqi: number | null;
  dominant_aqi_category: string | null;
  pct_days_above_naaqs: number | null;
  usable_stations: number | null;
  total_stations: number | null;
  regime_label: string | null;
}

export default function CitiesIndexPage() {
  const [cities, setCities] = useState<CityListItem[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ cities: CityListItem[] }>("/api/v1/cities");
      setCities(res.cities);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load cities");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingPanel label="Loading Indian city environmental directory..." />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;

  const filtered = cities.filter(
    (c) =>
      c.city.toLowerCase().includes(query.toLowerCase()) ||
      c.state.toLowerCase().includes(query.toLowerCase()) ||
      c.region.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            City Environmental Dashboards
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Select a city for multi-pollutant trends, diurnal boundary-layer physics, satellite cross-checks, and forecasts.
          </p>
        </div>
        <div className="relative w-full sm:w-64">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter city, state, region..."
            className="w-full rounded-lg border border-[#1e2d44] bg-[#0d1522] py-2 pl-9 pr-3 text-sm text-white placeholder-slate-500 focus:border-emerald-500/50 focus:outline-none"
          />
        </div>
      </header>

      {filtered.length === 0 ? (
        <EmptyPanel
          title="No matching cities"
          description="Try clearing the search filter or syncing cities via `airwatch sync-cities`."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((c) => (
            <Link
              key={c.city}
              href={`/cities/${encodeURIComponent(c.city)}`}
              className="group rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5 transition hover:border-emerald-500/40 hover:bg-[#121d2f]"
            >
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-base font-bold text-white group-hover:text-emerald-300">
                    {c.city}
                  </h2>
                  <p className="text-xs text-slate-400">
                    {c.state} · {c.region}
                  </p>
                </div>
                <AqiBadge category={c.dominant_aqi_category} aqi={c.avg_aqi} />
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2 border-y border-[#1e2d44] py-3 text-xs">
                <div>
                  <div className="text-slate-500">30d PM2.5</div>
                  <div className="mt-0.5 font-semibold text-white">
                    {c.avg_pm25 ?? "—"} µg/m³
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">&gt; NAAQS</div>
                  <div className="mt-0.5 font-semibold text-amber-300">
                    {c.pct_days_above_naaqs ?? "—"}%
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Stations</div>
                  <div className="mt-0.5 font-semibold text-sky-300">
                    {c.usable_stations ?? 0}/{c.total_stations ?? 0}
                  </div>
                </div>
              </div>

              <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
                <span>{c.regime_label || "Pending regime clustering"}</span>
                <ArrowRight className="h-4 w-4 text-emerald-400 transition-transform group-hover:translate-x-1" />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
