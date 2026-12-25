"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  ExternalLink,
  Flame,
  Globe2,
  Info,
  Wind,
} from "lucide-react";

import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";

interface CityEventImpact {
  event_id: string;
  title: string;
  category: string;
  status: string;
  event_date: string;
  event_date_ist: string;
  lat: number;
  lon: number;
  city: string;
  distance_km: number;
  source_url: string | null;
  city_pm25_day_before: number | null;
  city_pm25_event_day: number | null;
  city_pm25_next_day: number | null;
  city_pm25_day_after_2: number | null;
  next_day_pm25_delta: number | null;
  city_wind_ms: number | null;
  city_pblh_m: number | null;
}

interface GlobalEvent {
  event_id: string;
  title: string;
  category: string;
  status: string;
  event_date: string;
  lat: number;
  lon: number;
  source_url: string | null;
}

interface EventsResponse {
  city_impacts: CityEventImpact[];
  global_recent_events: GlobalEvent[];
  methodology_note: string;
}

const CITIES = [
  "Delhi",
  "Mumbai",
  "Bengaluru",
  "Chennai",
  "Kolkata",
  "Hyderabad",
  "Pune",
  "Ahmedabad",
  "Jaipur",
  "Lucknow",
  "Patna",
  "Kanpur",
  "Varanasi",
  "Ludhiana",
  "Nagpur",
];

export default function EventsTrackerPage() {
  const [cityFilter, setCityFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [data, setData] = useState<EventsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams();
    if (cityFilter) params.set("city", cityFilter);
    if (categoryFilter) params.set("category", categoryFilter);
    const qs = params.toString() ? `?${params.toString()}` : "";
    try {
      const res = await apiFetch<EventsResponse>(`/api/v1/events${qs}`);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load NASA EONET hazard tracker.");
    } finally {
      setLoading(false);
    }
  }, [cityFilter, categoryFilter]);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  const categories = Array.from(
    new Set(
      [
        ...(data?.city_impacts.map((e) => e.category) || []),
        ...(data?.global_recent_events.map((e) => e.category) || []),
      ].filter(Boolean)
    )
  );

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
              <Flame className="h-3.5 w-3.5" />
              Satellite Hazard Proximity · NASA EONET
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              Environmental Event Impact Tracker
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Track wildfires, dust storms, and severe weather hazards detected within 600 km of
              monitored Indian cities alongside before-and-after city PM2.5 and wind context.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                City Proximity
              </span>
              <select
                value={cityFilter}
                onChange={(e) => setCityFilter(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-700 focus:outline-none"
              >
                <option value="">All Monitored Cities</option>
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Hazard Category
              </span>
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-700 focus:outline-none"
              >
                <option value="">All Categories</option>
                {categories.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
      </section>

      {loading ? (
        <LoadingPanel label="Fetching NASA EONET hazard intersections and city pollution deltas..." />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadEvents} />
      ) : !data ? (
        <EmptyPanel
          title="No hazard data available"
          description="Check pipeline status for NASA EONET ingestion."
        />
      ) : (
        <>
          <div className="flex items-start gap-2.5 rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-xs text-sky-900">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
            <p>{data.methodology_note}</p>
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Nearby City Event Intersections ({data.city_impacts.length})
                </h2>
                <p className="text-xs text-slate-500">
                  Before, event-day, and next-day fine-particle averages near each detected event
                </p>
              </div>
            </div>

            {data.city_impacts.length === 0 ? (
              <EmptyPanel
                title="No spatial hazard intersections found"
                description="No recent NASA EONET events matched the selected filters within 600 km of monitored cities."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[780px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="pb-3 pr-4">Event & Date</th>
                      <th className="pb-3 pr-4">City & Distance</th>
                      <th className="pb-3 pr-4">Day Before</th>
                      <th className="pb-3 pr-4">Event Day</th>
                      <th className="pb-3 pr-4">Next Day</th>
                      <th className="pb-3 pr-4">24h Change</th>
                      <th className="pb-3">Wind & Mixing</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.city_impacts.map((item) => {
                      const delta = item.next_day_pm25_delta;
                      return (
                        <tr key={`${item.event_id}-${item.city}`} className="hover:bg-slate-50/70">
                          <td className="py-3 pr-4">
                            <div className="font-medium text-slate-900">{item.title}</div>
                            <div className="mt-0.5 flex items-center gap-2 text-xs text-slate-500">
                              <span className="rounded-md bg-amber-50 px-1.5 py-0.5 font-medium text-amber-800">
                                {item.category}
                              </span>
                              <span>{item.event_date_ist}</span>
                              {item.source_url && (
                                <a
                                  href={item.source_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-0.5 text-sky-700 hover:underline"
                                >
                                  Source
                                  <ExternalLink className="h-3 w-3" />
                                </a>
                              )}
                            </div>
                          </td>
                          <td className="py-3 pr-4">
                            <div className="font-semibold text-slate-900">{item.city}</div>
                            <div className="text-xs text-slate-500">
                              {item.distance_km?.toFixed(0) ?? "—"} km away
                            </div>
                          </td>
                          <td className="py-3 pr-4 text-slate-600">
                            {item.city_pm25_day_before?.toFixed(1) ?? "—"} µg/m³
                          </td>
                          <td className="py-3 pr-4 font-medium text-slate-900">
                            {item.city_pm25_event_day?.toFixed(1) ?? "—"} µg/m³
                          </td>
                          <td className="py-3 pr-4 font-medium text-slate-900">
                            {item.city_pm25_next_day?.toFixed(1) ?? "—"} µg/m³
                          </td>
                          <td className="py-3 pr-4">
                            {delta !== null && delta !== undefined ? (
                              <span
                                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${
                                  delta > 0
                                    ? "bg-rose-50 text-rose-700"
                                    : "bg-emerald-50 text-emerald-700"
                                }`}
                              >
                                {delta > 0 ? (
                                  <ArrowUpRight className="h-3.5 w-3.5" />
                                ) : (
                                  <ArrowDownRight className="h-3.5 w-3.5" />
                                )}
                                {delta > 0 ? `+${delta.toFixed(1)}` : delta.toFixed(1)} µg/m³
                              </span>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td className="py-3 text-xs text-slate-600">
                            <span className="inline-flex items-center gap-1">
                              <Wind className="h-3.5 w-3.5 text-sky-700" />
                              {item.city_wind_ms?.toFixed(1) ?? "—"} m/s
                            </span>
                            <div className="text-[11px] text-slate-400">
                              Mixing layer: {item.city_pblh_m?.toFixed(0) ?? "—"} m
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex items-center gap-2">
              <Globe2 className="h-4 w-4 text-sky-700" />
              <h2 className="text-base font-semibold text-slate-900">
                Regional & Global Natural Events Feed ({data.global_recent_events.length})
              </h2>
            </div>

            {data.global_recent_events.length === 0 ? (
              <p className="text-sm text-slate-500">No raw events currently ingested.</p>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                {data.global_recent_events.slice(0, 12).map((ev) => (
                  <div
                    key={ev.event_id}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-700 shadow-2xs">
                        {ev.category}
                      </span>
                      <span className="text-[11px] text-slate-500">
                        {String(ev.event_date).slice(0, 10)}
                      </span>
                    </div>
                    <h3 className="mt-2 line-clamp-2 text-sm font-semibold text-slate-900">
                      {ev.title}
                    </h3>
                    <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
                      <span>
                        {ev.lat.toFixed(2)}°, {ev.lon.toFixed(2)}°
                      </span>
                      {ev.source_url && (
                        <a
                          href={ev.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-sky-700 hover:underline"
                        >
                          NASA EONET
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
