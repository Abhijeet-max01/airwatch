"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { AqiBadge } from "@/components/AqiBadge";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface CityDetailResponse {
  city: {
    city: string;
    state: string;
    region: string;
    elevation_m: number | null;
    population_millions: number;
    regime_label: string | null;
    regime_summary: string | null;
  };
  daily: Array<{
    reading_date: string;
    avg_pm25: number | null;
    peak_pm25: number | null;
    avg_pm10: number | null;
    avg_no2: number | null;
    avg_o3: number | null;
    avg_wind_speed_ms: number | null;
    avg_pblh_m: number | null;
    avg_cams_pm25: number | null;
    solar_radiation_kwh_m2: number | null;
    aqi_value: number;
    aqi_category: string;
  }>;
  diurnal_profile: Array<{
    hour_of_day: number;
    avg_pm25: number;
    avg_pblh_m: number | null;
    avg_wind_speed_ms: number | null;
    cleanest_rank: number;
  }>;
  weather_regimes: Array<{
    dispersion_regime: string;
    hours: number;
    avg_pm25: number;
    avg_wind_ms: number;
    avg_pblh_m: number;
  }>;
  sat_vs_ground: Array<{
    reading_date: string;
    ground_pm25: number;
    satellite_cams_pm25: number;
    abs_error_pm25: number;
  }>;
  stations: Array<{
    location_id: number;
    station_name: string;
    agency: string | null;
    readings: number;
    coverage: number;
    stuck_share: number;
    anomaly_share: number;
    reliability_score: number;
    is_usable: boolean;
    quality_note: string;
  }>;
  forecasts: Array<{
    horizon_hours: number;
    model_name: string;
    predicted_pm25: number;
    lower_ci_pm25: number;
    upper_ci_pm25: number;
    predicted_aqi: number;
    predicted_category: string;
    risk_level: string;
  }>;
}

export default function CityDetailPage() {
  const params = useParams<{ city: string }>();
  const cityParam = decodeURIComponent(params.city);

  const [days, setDays] = useState(30);
  const [data, setData] = useState<CityDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<CityDetailResponse>(
        `/api/v1/cities/${encodeURIComponent(cityParam)}?days=${days}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load city analytics");
    } finally {
      setLoading(false);
    }
  }, [cityParam, days]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingPanel label={`Loading telemetry for ${cityParam}...`} />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return null;

  const { city, daily, diurnal_profile, weather_regimes, stations, forecasts } = data;
  const cleanestHour = diurnal_profile.find((h) => h.cleanest_rank === 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Link
            href="/cities"
            className="mb-2 inline-flex items-center gap-1 text-xs text-slate-400 hover:text-emerald-300"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Cities
          </Link>
          <h1 className="text-2xl font-bold text-white">
            {city.city} <span className="text-base font-normal text-slate-400">· {city.state}</span>
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            {city.region} · Elevation {city.elevation_m ?? "—"}m · Pop {city.population_millions}M
            {city.regime_label ? ` · ML Regime: ${city.regime_label}` : ""}
          </p>
        </div>

        <div className="flex gap-1.5">
          {[14, 30, 60, 90].map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                days === d
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border-[#1e2d44] bg-[#0d1522] text-slate-400"
              }`}
            >
              {d}d
            </button>
          ))}
        </div>
      </div>

      {/* Forecasts Banner */}
      {forecasts.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2">
          {forecasts.map((f) => (
            <div
              key={f.horizon_hours}
              className="flex items-center justify-between rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4"
            >
              <div>
                <div className="text-xs font-medium text-slate-400">
                  +{f.horizon_hours}h ML Forecast ({f.model_name})
                </div>
                <div className="mt-1 text-xl font-bold text-white">
                  {f.predicted_pm25} µg/m³{" "}
                  <span className="text-xs font-normal text-slate-400">
                    (80% CI: {f.lower_ci_pm25}–{f.upper_ci_pm25})
                  </span>
                </div>
              </div>
              <div className="text-right">
                <AqiBadge category={f.predicted_category} aqi={f.predicted_aqi} />
                <div className="mt-1 text-xs text-slate-400">Spike risk: {f.risk_level}</div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Daily Multi-Pollutant + Satellite Chart */}
      <section className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
        <h2 className="mb-1 text-base font-semibold text-white">
          Ground PM2.5 vs. Copernicus CAMS Satellite &amp; PM10 ({days} days)
        </h2>
        <p className="mb-4 text-xs text-slate-400">
          Dotted lines show India NAAQS (60 µg/m³) and WHO 24h guideline (15 µg/m³)
        </p>

        {daily.length === 0 ? (
          <EmptyPanel
            title="No daily aggregates yet"
            description="Run ingestion and dbt build to populate Gold daily trends."
          />
        ) : (
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={daily}>
                <CartesianGrid stroke="#1e2d44" strokeDasharray="3 3" />
                <XAxis dataKey="reading_date" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0d1522",
                    border: "1px solid #1e2d44",
                    borderRadius: "8px",
                  }}
                />
                <Legend />
                <ReferenceLine y={60} stroke="#f59e0b" strokeDasharray="4 4" label="NAAQS 60" />
                <ReferenceLine y={15} stroke="#10b981" strokeDasharray="4 4" label="WHO 15" />
                <Area
                  type="monotone"
                  dataKey="avg_pm25"
                  name="Ground PM2.5"
                  stroke="#10b981"
                  fill="#10b981"
                  fillOpacity={0.18}
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="avg_cams_pm25"
                  name="CAMS Satellite PM2.5"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="avg_pm10"
                  name="Ground PM10"
                  stroke="#a78bfa"
                  strokeWidth={1.5}
                  dot={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {/* Diurnal Profile + Weather Dispersion Regimes */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
          <h2 className="mb-1 text-base font-semibold text-white">
            Diurnal Profile &amp; Boundary Layer Physics (IST)
          </h2>
          <p className="mb-4 text-xs text-slate-400">
            {cleanestHour
              ? `Cleanest outdoor window: ${String(cleanestHour.hour_of_day).padStart(2, "0")}:00 IST (${cleanestHour.avg_pm25} µg/m³)`
              : "Average PM2.5 vs. Planetary Boundary Layer Height across 24 hours"}
          </p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={diurnal_profile}>
                <CartesianGrid stroke="#1e2d44" strokeDasharray="3 3" />
                <XAxis dataKey="hour_of_day" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" stroke="#10b981" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="right" orientation="right" stroke="#38bdf8" tick={{ fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0d1522",
                    border: "1px solid #1e2d44",
                    borderRadius: "8px",
                  }}
                />
                <Legend />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="avg_pm25"
                  name="PM2.5 (µg/m³)"
                  stroke="#10b981"
                  strokeWidth={2.5}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="avg_pblh_m"
                  name="Boundary Layer (m)"
                  stroke="#38bdf8"
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
          <h2 className="mb-1 text-base font-semibold text-white">
            Atmospheric Dispersion Regimes
          </h2>
          <p className="mb-4 text-xs text-slate-400">
            Mean PM2.5 grouped by wind ventilation and boundary-layer trapping
          </p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weather_regimes} layout="vertical">
                <CartesianGrid stroke="#1e2d44" strokeDasharray="3 3" />
                <XAxis type="number" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis
                  dataKey="dispersion_regime"
                  type="category"
                  width={150}
                  stroke="#94a3b8"
                  tick={{ fontSize: 11 }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0d1522",
                    border: "1px solid #1e2d44",
                    borderRadius: "8px",
                  }}
                />
                <Bar dataKey="avg_pm25" name="Avg PM2.5" fill="#f59e0b" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      {/* Station Reliability Table */}
      <section className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
        <h2 className="mb-3 text-base font-semibold text-white">
          Ground Station Reliability Audit
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#1e2d44] text-slate-400">
              <tr>
                <th className="py-2 pr-3">Station</th>
                <th className="py-2 pr-3">Agency</th>
                <th className="py-2 pr-3">Readings</th>
                <th className="py-2 pr-3">Coverage</th>
                <th className="py-2 pr-3">Stuck %</th>
                <th className="py-2 pr-3">Score</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2d44]/60">
              {stations.map((s) => (
                <tr key={s.location_id}>
                  <td className="py-2.5 pr-3 font-medium text-white">{s.station_name}</td>
                  <td className="py-2.5 pr-3 text-slate-400">{s.agency || "—"}</td>
                  <td className="py-2.5 pr-3">{s.readings}</td>
                  <td className="py-2.5 pr-3">{Math.round(s.coverage * 100)}%</td>
                  <td className="py-2.5 pr-3">{Math.round(s.stuck_share * 100)}%</td>
                  <td className="py-2.5 pr-3 font-mono">{s.reliability_score}</td>
                  <td className="py-2.5">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        s.is_usable
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-rose-500/15 text-rose-300"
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
      </section>
    </div>
  );
}
