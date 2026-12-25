"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowRight, BarChart3, CloudSun, FlaskConical, Search } from "lucide-react";

import { AqiBadge } from "@/components/AqiBadge";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";

interface CityItem {
  city: string;
  state: string;
  region: string;
  lat: number;
  lon: number;
  elevation_m: number | null;
  population_millions: number | null;
  avg_pm25: number | null;
  peak_pm25: number | null;
  avg_aqi: number | null;
  dominant_aqi_category: string | null;
  pct_days_above_naaqs: number | null;
  usable_stations: number | null;
  total_stations: number | null;
  avg_station_reliability: number | null;
  pollution_rank: number | null;
  regime_label: string | null;
}

export default function CitiesDirectoryPage() {
  const [cities, setCities] = useState<CityItem[]>([]);
  const [search, setSearch] = useState("");
  const [regionFilter, setRegionFilter] = useState("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCities = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ cities: CityItem[] }>("/api/v1/cities");
      setCities(res.cities || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load monitored cities.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCities();
  }, [loadCities]);

  const regions = useMemo(() => {
    return ["All", ...Array.from(new Set(cities.map((c) => c.region).filter(Boolean)))];
  }, [cities]);

  const filtered = useMemo(() => {
    return cities.filter((c) => {
      const matchRegion = regionFilter === "All" || c.region === regionFilter;
      const q = search.trim().toLowerCase();
      const matchSearch =
        !q || c.city.toLowerCase().includes(q) || c.state.toLowerCase().includes(q);
      return matchRegion && matchSearch;
    });
  }, [cities, regionFilter, search]);

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              <BarChart3 className="h-3.5 w-3.5" />
              30-Day City Environmental Profiles
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              Monitored Indian Cities
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-600">
              Explore air-quality averages, CPCB 24h benchmark exceedances, weather dispersion
              patterns, and station health across all 15 monitored cities.
            </p>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search city or state..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-teal-700 focus:outline-none sm:w-56"
              />
            </div>

            <select
              value={regionFilter}
              onChange={(e) => setRegionFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-700 focus:outline-none"
            >
              {regions.map((r) => (
                <option key={r} value={r}>
                  {r === "All" ? "All Regions" : r}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      {loading ? (
        <LoadingPanel label="Loading 30-day city leaderboard and station health..." />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadCities} />
      ) : filtered.length === 0 ? (
        <EmptyPanel
          title="No cities matched your search"
          description="Try clearing your search term or selecting All Regions."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((c) => (
            <div
              key={c.city}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-slate-300"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      {c.pollution_rank && (
                        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-bold text-slate-700">
                          #{c.pollution_rank}
                        </span>
                      )}
                      <h2 className="text-lg font-bold text-slate-900">{c.city}</h2>
                    </div>
                    <p className="text-xs text-slate-500">
                      {c.state} · {c.region}
                    </p>
                  </div>
                  <AqiBadge category={c.dominant_aqi_category} aqi={c.avg_aqi} />
                </div>

                <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center">
                  <div>
                    <p className="text-[11px] text-slate-500">30d PM2.5</p>
                    <p className="text-sm font-bold text-slate-900">
                      {c.avg_pm25?.toFixed(1) ?? "—"}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-slate-500">Peak Daily</p>
                    <p className="text-sm font-bold text-slate-900">
                      {c.peak_pm25?.toFixed(0) ?? "—"}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-slate-500">Days &gt; 60</p>
                    <p className="text-sm font-bold text-slate-900">
                      {c.pct_days_above_naaqs !== null && c.pct_days_above_naaqs !== undefined
                        ? `${c.pct_days_above_naaqs.toFixed(0)}%`
                        : "—"}
                    </p>
                  </div>
                </div>

                <div className="mt-3 space-y-1 text-xs text-slate-600">
                  <div className="flex items-center justify-between">
                    <span>Active usable stations:</span>
                    <span className="font-semibold text-slate-800">
                      {c.usable_stations ?? 0}/{c.total_stations ?? 0} (
                      {c.avg_station_reliability?.toFixed(0) ?? "—"}% health)
                    </span>
                  </div>
                  {c.regime_label && (
                    <div className="flex items-center justify-between">
                      <span>Typical pattern:</span>
                      <span className="font-medium text-teal-800">{c.regime_label}</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                <Link
                  href={`/cities/${encodeURIComponent(c.city)}`}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-slate-900 hover:text-teal-700"
                >
                  Full City Profile
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                <div className="flex items-center gap-3 text-xs">
                  <Link
                    href={`/weather?city=${encodeURIComponent(c.city)}`}
                    className="inline-flex items-center gap-1 text-sky-700 hover:underline"
                  >
                    <CloudSun className="h-3.5 w-3.5" />
                    Weather
                  </Link>
                  <Link
                    href={`/investigate?city=${encodeURIComponent(c.city)}`}
                    className="inline-flex items-center gap-1 text-teal-700 hover:underline"
                  >
                    <FlaskConical className="h-3.5 w-3.5" />
                    Investigate
                  </Link>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
