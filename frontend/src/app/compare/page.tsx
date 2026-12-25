"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Download, GitCompare } from "lucide-react";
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
import { API_BASE_URL, apiFetch } from "@/lib/api";
import { ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface CompareResponse {
  cities_requested: string[];
  days: number;
  summary: Array<{
    city: string;
    avg_pm25: number | null;
    peak_pm25: number | null;
    avg_pm10: number | null;
    avg_no2: number | null;
    avg_o3: number | null;
    avg_temp_c: number | null;
    avg_wind_ms: number | null;
    avg_pblh_m: number | null;
    total_precip_mm: number | null;
    days_tracked: number;
    pct_above_naaqs: number;
  }>;
  daily_series: Array<{
    reading_date: string;
    city: string;
    avg_pm25: number | null;
    avg_pm10: number | null;
    avg_temp_c: number | null;
    avg_wind_speed_ms: number | null;
  }>;
}

const CITY_PALETTE = ["#0f766e", "#0369a1", "#b45309", "#be123c", "#6d28d9"];

export default function ComparisonLabPage() {
  const [allCities, setAllCities] = useState<string[]>([
    "Delhi",
    "Mumbai",
    "Bengaluru",
    "Kolkata",
    "Chennai",
    "Gurugram",
    "Lucknow",
    "Pune",
  ]);
  const [selected, setSelected] = useState<string[]>(["Delhi", "Mumbai", "Bengaluru"]);
  const [days, setDays] = useState(30);
  const [metric, setMetric] = useState<"avg_pm25" | "avg_pm10" | "avg_temp_c" | "avg_wind_speed_ms">("avg_pm25");
  const [data, setData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ cities: Array<{ city: string }> }>("/api/v1/cities")
      .then((res) => {
        if (res.cities.length > 0) setAllCities(res.cities.map((c) => c.city));
      })
      .catch(() => {});
  }, []);

  const load = useCallback(async (citiesList: string[], d: number) => {
    if (citiesList.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<CompareResponse>(
        `/api/v1/compare?cities=${encodeURIComponent(citiesList.join(","))}&days=${d}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load city comparison");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(selected, days);
  }, [selected, days, load]);

  function toggleCity(c: string) {
    setSelected((prev) => {
      if (prev.includes(c)) {
        return prev.length > 1 ? prev.filter((x) => x !== c) : prev;
      }
      if (prev.length >= 5) return prev;
      return [...prev, c];
    });
  }

  const pivoted = useMemo(() => {
    if (!data) return [];
    const map = new Map<string, Record<string, string | number | null>>();
    for (const row of data.daily_series) {
      const entry = map.get(row.reading_date) || { reading_date: row.reading_date };
      entry[row.city] = row[metric];
      map.set(row.reading_date, entry);
    }
    return Array.from(map.values());
  }, [data, metric]);

  if (loading && !data) return <LoadingPanel label="Loading multi-city comparison laboratory..." />;
  if (error) return <ErrorPanel message={error} onRetry={() => load(selected, days)} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <header className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
              <GitCompare className="h-3.5 w-3.5 text-teal-700" /> Multi-City &amp; Period Comparison
            </div>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
              Pollution &amp; Weather Comparison Laboratory
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Compare up to 5 Indian cities side-by-side across pollutants, weather conditions, and national-standard exceedance rates, or export research datasets.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <a
              href={`${API_BASE_URL}/api/v1/export/data?dataset=daily&days=${days}&format=csv`}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5 text-teal-700" /> Export Daily CSV
            </a>
            <a
              href={`${API_BASE_URL}/api/v1/export/data?dataset=daily&days=${days}&format=json`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5 text-sky-700" /> Export JSON
            </a>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-1.5">
          {allCities.map((c) => {
            const active = selected.includes(c);
            return (
              <button
                key={c}
                onClick={() => toggleCity(c)}
                className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                  active
                    ? "border-teal-600 bg-teal-50 text-teal-900"
                    : "border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100"
                }`}
              >
                {c}
              </button>
            );
          })}
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3 text-xs">
          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-0.5">
            {[14, 30, 60, 90].map((d) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={`rounded-lg px-2.5 py-1 font-semibold ${
                  days === d ? "bg-white text-slate-900 shadow-xs" : "text-slate-600"
                }`}
              >
                {d} days
              </button>
            ))}
          </div>

          <select
            value={metric}
            onChange={(e) => setMetric(e.target.value as typeof metric)}
            className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 font-medium text-slate-800"
          >
            <option value="avg_pm25">Fine Particles (PM2.5 µg/m³)</option>
            <option value="avg_pm10">Coarse Dust (PM10 µg/m³)</option>
            <option value="avg_temp_c">Temperature (°C)</option>
            <option value="avg_wind_speed_ms">Wind Speed (m/s)</option>
          </select>
        </div>
      </header>

      {/* Chart */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="mb-3 text-base font-bold text-slate-900">Side-by-Side Daily Trajectory</h2>
        <div className="h-80 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={pivoted}>
              <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
              <XAxis dataKey="reading_date" stroke="#64748b" tick={{ fontSize: 11 }} />
              <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              {selected.map((c, idx) => (
                <Line
                  key={c}
                  type="monotone"
                  dataKey={c}
                  stroke={CITY_PALETTE[idx % CITY_PALETTE.length]}
                  strokeWidth={2.2}
                  dot={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Summary Table */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="mb-3 text-base font-bold text-slate-900">
          Comparative Summary ({days} Days)
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr>
                <th className="py-2 pr-3">City</th>
                <th className="py-2 pr-3">Avg PM2.5</th>
                <th className="py-2 pr-3">Peak PM2.5</th>
                <th className="py-2 pr-3">Avg PM10</th>
                <th className="py-2 pr-3">NO2 / O3</th>
                <th className="py-2 pr-3">Avg Temp</th>
                <th className="py-2 pr-3">Avg Wind</th>
                <th className="py-2 pr-3">Mixing Height</th>
                <th className="py-2">% &gt; 60 µg/m³</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.summary.map((row) => (
                <tr key={row.city}>
                  <td className="py-2.5 pr-3 font-bold text-slate-900">{row.city}</td>
                  <td className="py-2.5 pr-3 font-semibold">{row.avg_pm25 ?? "—"} µg/m³</td>
                  <td className="py-2.5 pr-3">{row.peak_pm25 ?? "—"} µg/m³</td>
                  <td className="py-2.5 pr-3">{row.avg_pm10 ?? "—"}</td>
                  <td className="py-2.5 pr-3">
                    {row.avg_no2 ?? "—"} / {row.avg_o3 ?? "—"}
                  </td>
                  <td className="py-2.5 pr-3">{row.avg_temp_c ?? "—"}°C</td>
                  <td className="py-2.5 pr-3">{row.avg_wind_ms ?? "—"} m/s</td>
                  <td className="py-2.5 pr-3">{row.avg_pblh_m ?? "—"} m</td>
                  <td className="py-2.5 font-semibold text-amber-800">{row.pct_above_naaqs}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
