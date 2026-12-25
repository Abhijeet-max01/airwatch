"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Flame, SearchCheck, ShieldAlert } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface CityItem {
  city: string;
}

interface InvestigationResponse {
  city: string;
  window: {
    start_date: string;
    end_date: string;
    baseline_start: string;
    baseline_end: string;
    days: number;
  };
  metrics: {
    pm25: { before: number | null; during: number | null; after: number | null; pct_change: number | null };
    pm10: { before: number | null; during: number | null; after: number | null };
    no2: { before: number | null; during: number | null };
    o3: { before: number | null; during: number | null };
    wind_speed_ms: { before: number | null; during: number | null };
    boundary_layer_height_m: { before: number | null; during: number | null };
    humidity_pct: { before: number | null; during: number | null };
    precip_mm: { before: number; during: number };
  };
  timeline: Array<{
    reading_date: string;
    avg_pm25: number | null;
    avg_pm10: number | null;
    avg_wind_speed_ms: number | null;
    avg_pblh_m: number | null;
  }>;
  nearby_events: Array<{
    event_id: string;
    title: string;
    category: string;
    event_date_ist: string;
    distance_km: number;
    next_day_pm25_delta: number | null;
  }>;
  stations: Array<{
    station_name: string;
    agency: string | null;
    coverage: number;
    reliability_score: number;
    is_usable: boolean;
    quality_note: string;
  }>;
  assessment: {
    confidence: string;
    usable_stations: number;
    total_stations: number;
    observed_facts: string[];
    possible_contributing_factors: string[];
    limitation_note: string;
  };
}

export default function InvestigationCentrePage() {
  const [cities, setCities] = useState<string[]>(["Delhi", "Mumbai", "Bengaluru", "Gurugram", "Lucknow"]);
  const [city, setCity] = useState("Delhi");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [data, setData] = useState<InvestigationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ cities: CityItem[] }>("/api/v1/cities")
      .then((res) => {
        if (res.cities.length > 0) setCities(res.cities.map((c) => c.city));
      })
      .catch(() => {});
  }, []);

  const runInvestigation = useCallback(async (c: string, s?: string, e?: string) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ city: c });
      if (s) qs.set("start_date", s);
      if (e) qs.set("end_date", e);
      const res = await apiFetch<InvestigationResponse>(`/api/v1/investigate?${qs.toString()}`);
      setData(res);
      if (!s) setStartDate(res.window.start_date);
      if (!e) setEndDate(res.window.end_date);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run investigation");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void runInvestigation("Delhi");
  }, [runInvestigation]);

  if (loading && !data) return <LoadingPanel label="Investigating historical pollutants, meteorology, and nearby events..." />;
  if (error) return <ErrorPanel message={error} onRetry={() => runInvestigation(city, startDate, endDate)} />;
  if (!data) return null;

  const { metrics, assessment } = data;

  return (
    <div className="space-y-6">
      <header className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
              <SearchCheck className="h-3.5 w-3.5 text-teal-700" /> Evidence-Based Pollution Investigation
            </div>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
              Pollution Investigation Centre
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Select a city and date window to inspect what changed compared with the preceding baseline period, alongside weather, events, and sensor confidence.
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void runInvestigation(city, startDate, endDate);
            }}
            className="flex flex-wrap items-end gap-2.5"
          >
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-500">City</label>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900"
              >
                {cities.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-500">From</label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-500">To</label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="rounded-xl bg-[#0f172a] px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {loading ? "Investigating..." : "Investigate"}
            </button>
          </form>
        </div>
      </header>

      {/* Before / During / After Comparison Cards */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Fine Particles (PM2.5)</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">
            {metrics.pm25.during ?? "—"} µg/m³
          </div>
          <div className="mt-1 text-xs text-slate-600">
            Prior {data.window.days}d: {metrics.pm25.before ?? "—"} µg/m³
            {metrics.pm25.pct_change !== null && (
              <span className={`ml-1.5 font-semibold ${metrics.pm25.pct_change > 0 ? "text-rose-700" : "text-teal-700"}`}>
                ({metrics.pm25.pct_change > 0 ? "+" : ""}{metrics.pm25.pct_change}%)
              </span>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Coarse Dust (PM10) &amp; Gases</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">
            {metrics.pm10.during ?? "—"} µg/m³
          </div>
          <div className="mt-1 text-xs text-slate-600">
            NO2: {metrics.no2.during ?? "—"} · O3: {metrics.o3.during ?? "—"} µg/m³
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Wind &amp; Mixing Layer</div>
          <div className="mt-1 text-2xl font-bold text-sky-800">
            {metrics.wind_speed_ms.during ?? "—"} m/s
          </div>
          <div className="mt-1 text-xs text-slate-600">
            Mixing height: {metrics.boundary_layer_height_m.during ?? "—"} m (prior: {metrics.boundary_layer_height_m.before ?? "—"} m)
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-xs font-medium text-slate-500">Evidence Confidence</div>
          <div className="mt-1 flex items-center gap-2 text-2xl font-bold text-teal-800">
            <CheckCircle2 className="h-5 w-5" /> {assessment.confidence}
          </div>
          <div className="mt-1 text-xs text-slate-600">
            {assessment.usable_stations}/{assessment.total_stations} reliable stations
          </div>
        </div>
      </section>

      {/* Evidence Separation + Timeline Chart */}
      <section className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div>
            <h2 className="text-sm font-bold text-slate-900">1. Observed Facts</h2>
            <div className="mt-2 space-y-1.5 text-xs leading-relaxed text-slate-700">
              {assessment.observed_facts.length > 0 ? (
                assessment.observed_facts.map((f, i) => <p key={i}>• {f}</p>)
              ) : (
                <p>No complete ground measurements were logged for this exact date window.</p>
              )}
            </div>
          </div>

          <div className="border-t border-slate-100 pt-3">
            <h2 className="text-sm font-bold text-slate-900">2. Possible Contributing Factors</h2>
            <div className="mt-2 space-y-1.5 text-xs leading-relaxed text-slate-700">
              {assessment.possible_contributing_factors.length > 0 ? (
                assessment.possible_contributing_factors.map((f, i) => <p key={i}>• {f}</p>)
              ) : (
                <p>No extreme low-wind stagnation or nearby wildfire/dust events stood out in this window.</p>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-[11px] text-amber-900">
            <div className="flex items-center gap-1.5 font-semibold">
              <AlertCircle className="h-3.5 w-3.5" /> Methodological Boundary
            </div>
            <p className="mt-1 leading-relaxed">{assessment.limitation_note}</p>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-3">
          <h2 className="mb-1 text-base font-bold text-slate-900">
            Before, During &amp; After Timeline ({data.window.baseline_start} → {data.window.end_date})
          </h2>
          <p className="mb-4 text-xs text-slate-500">
            Daily fine particles (PM2.5) overlaid with wind speed (m/s)
          </p>
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.timeline}>
                <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                <XAxis dataKey="reading_date" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" stroke="#0f766e" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="right" orientation="right" stroke="#0369a1" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="avg_pm25"
                  name="Avg PM2.5 (µg/m³)"
                  stroke="#0f766e"
                  strokeWidth={2.5}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="avg_wind_speed_ms"
                  name="Wind Speed (m/s)"
                  stroke="#0369a1"
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      {/* Nearby Events & Station Health */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-3 flex items-center gap-2">
            <Flame className="h-4 w-4 text-orange-600" />
            <h2 className="text-base font-bold text-slate-900">Recorded Nearby Environmental Events</h2>
          </div>
          {data.nearby_events.length === 0 ? (
            <p className="text-xs text-slate-500">No NASA EONET wildfire or dust events recorded within 600 km during this period.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {data.nearby_events.map((ev) => (
                <div key={ev.event_id} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <div className="font-semibold text-slate-900">{ev.title}</div>
                  <div className="mt-0.5 text-slate-600">
                    {ev.category} · {ev.event_date_ist} · {ev.distance_km} km away · Next-day PM2.5 delta: {ev.next_day_pm25_delta ?? "—"} µg/m³
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-3 flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-teal-700" />
            <h2 className="text-base font-bold text-slate-900">Station Reliability During Window</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Station</th>
                  <th className="py-2 pr-3">Coverage</th>
                  <th className="py-2 pr-3">Score</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.stations.map((s) => (
                  <tr key={s.station_name}>
                    <td className="py-2 pr-3 font-medium text-slate-900">{s.station_name}</td>
                    <td className="py-2 pr-3">{Math.round(s.coverage * 100)}%</td>
                    <td className="py-2 pr-3 font-mono">{s.reliability_score}%</td>
                    <td className="py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          s.is_usable ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"
                        }`}
                      >
                        {s.quality_note}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </div>
  );
}
