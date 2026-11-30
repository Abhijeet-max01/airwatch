"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Clock,
  ShieldCheck,
  Wind,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatUtcDate, getAqiStyle } from "@/lib/aqi";
import { AqiBadge } from "@/components/AqiBadge";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface OverviewResponse {
  kpis: {
    cities_monitored: number;
    active_alerts: number;
    cities_above_naaqs_now: number;
    national_avg_pm25: number | null;
    latest_aq_utc: string | null;
    total_hourly_rows: number;
  };
  leaderboard: Array<{
    city: string;
    state: string;
    region: string;
    avg_pm25: number;
    peak_pm25: number;
    avg_aqi: number;
    dominant_aqi_category: string;
    pct_days_above_naaqs: number;
    population_exposure_index: number;
    usable_stations: number;
    total_stations: number;
    avg_station_reliability: number;
    pollution_rank: number;
  }>;
  latest_readings: Array<{
    city: string;
    state: string;
    ts_ist: string;
    pm25: number;
    pm10: number | null;
    no2: number | null;
    o3: number | null;
    aqi_value: number;
    dominant_pollutant: string;
    aqi_category: string;
    wind_speed_ms: number | null;
    boundary_layer_height_m: number | null;
    cams_pm25: number | null;
  }>;
  alerts: Array<{
    alert_id: number;
    city: string;
    severity: string;
    title: string;
    explanation: string;
    created_at: string;
  }>;
  latest_briefing: {
    report_id: string;
    title: string;
    summary_markdown: string;
    provider: string;
    created_at: string;
  } | null;
}

export default function CommandCenterPage() {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<OverviewResponse>("/api/v1/overview");
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach AirWatch API");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingPanel label="Loading live environmental command center..." />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return null;

  const { kpis, leaderboard, latest_readings, alerts, latest_briefing } = data;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Environmental Command Center
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Real-time CPCB/OpenAQ ground telemetry, Copernicus CAMS atmospheric composition, and dispersion analytics across India.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 rounded-lg border border-[#1e2d44] bg-[#0d1522] px-3 py-1.5 text-xs text-slate-300">
          <Clock className="h-3.5 w-3.5 text-emerald-400" />
          <span>Latest Ground Reading: {formatUtcDate(kpis.latest_aq_utc)}</span>
        </div>
      </header>

      {/* KPI Strip */}
      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4">
          <div className="text-xs font-medium text-slate-400">Cities Monitored</div>
          <div className="mt-2 text-2xl font-bold text-white">{kpis.cities_monitored}</div>
          <div className="mt-1 text-xs text-slate-500">
            {kpis.total_hourly_rows.toLocaleString()} clean city-hours
          </div>
        </div>
        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4">
          <div className="text-xs font-medium text-slate-400">National Avg PM2.5</div>
          <div className="mt-2 text-2xl font-bold text-emerald-300">
            {kpis.national_avg_pm25 !== null ? `${kpis.national_avg_pm25} µg/m³` : "—"}
          </div>
          <div className="mt-1 text-xs text-slate-500">India NAAQS 24h limit: 60 µg/m³</div>
        </div>
        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4">
          <div className="text-xs font-medium text-slate-400">Cities &gt; NAAQS (60)</div>
          <div className="mt-2 text-2xl font-bold text-amber-300">
            {kpis.cities_above_naaqs_now}
          </div>
          <div className="mt-1 text-xs text-slate-500">Based on latest clean hourly window</div>
        </div>
        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4">
          <div className="text-xs font-medium text-slate-400">Active Alerts</div>
          <div className="mt-2 text-2xl font-bold text-rose-300">{kpis.active_alerts}</div>
          <div className="mt-1 text-xs text-slate-500">AQI thresholds + sensor health</div>
        </div>
      </section>

      {/* Live City Cards */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white">Live City Snapshot</h2>
          <Link
            href="/map"
            className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400 hover:text-emerald-300"
          >
            Open Geospatial Map <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {latest_readings.length === 0 ? (
          <EmptyPanel
            title="No city readings ingested yet"
            description="Run `airwatch init-db`, `airwatch sync-stations`, `airwatch ingest-aq`, `airwatch ingest-weather`, and `airwatch dbt build` to populate live Gold metrics."
          />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {latest_readings.map((r) => {
              const st = getAqiStyle(r.aqi_category);
              return (
                <Link
                  key={r.city}
                  href={`/cities/${encodeURIComponent(r.city)}`}
                  className="group rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4 transition hover:border-emerald-500/40 hover:bg-[#121d2f]"
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="text-sm font-semibold text-white group-hover:text-emerald-300">
                        {r.city}
                      </div>
                      <div className="text-[11px] text-slate-500">{r.state}</div>
                    </div>
                    <AqiBadge category={r.aqi_category} aqi={r.aqi_value} />
                  </div>

                  <div className="mt-3 flex items-baseline gap-1.5">
                    <span className="text-2xl font-bold" style={{ color: st.hex }}>
                      {r.pm25}
                    </span>
                    <span className="text-xs text-slate-400">µg/m³ PM2.5</span>
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-1.5 border-t border-[#1e2d44] pt-2.5 text-[11px] text-slate-400">
                    <div className="flex items-center gap-1">
                      <Wind className="h-3 w-3 text-sky-400" />
                      {r.wind_speed_ms ?? "—"} m/s
                    </div>
                    <div>PBLH: {r.boundary_layer_height_m ?? "—"} m</div>
                    <div>CAMS: {r.cams_pm25 ?? "—"}</div>
                    <div>Driver: {r.dominant_pollutant || "PM2.5"}</div>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      {/* Leaderboard & Alerts */}
      <section className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-white">
                30-Day City Pollution & Reliability Leaderboard
              </h2>
              <p className="text-xs text-slate-400">
                Computed from Gold daily aggregates after frozen-sensor & anomaly filtering
              </p>
            </div>
            <ShieldCheck className="h-5 w-5 text-emerald-400" />
          </div>

          {leaderboard.length === 0 ? (
            <EmptyPanel
              title="Leaderboard awaiting Gold models"
              description="Data appears after dbt builds gold.mart_city_leaderboard."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#1e2d44] text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">#</th>
                    <th className="py-2 pr-3">City</th>
                    <th className="py-2 pr-3">Avg PM2.5</th>
                    <th className="py-2 pr-3">NAQI</th>
                    <th className="py-2 pr-3">% &gt; NAAQS</th>
                    <th className="py-2 pr-3">Exposure Idx</th>
                    <th className="py-2">Stations</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1e2d44]/60">
                  {leaderboard.map((row) => (
                    <tr key={row.city} className="hover:bg-[#121d2f]">
                      <td className="py-2.5 pr-3 font-mono text-slate-400">
                        {row.pollution_rank}
                      </td>
                      <td className="py-2.5 pr-3 font-semibold text-white">
                        <Link
                          href={`/cities/${encodeURIComponent(row.city)}`}
                          className="hover:text-emerald-300"
                        >
                          {row.city}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-3 font-medium text-slate-200">
                        {row.avg_pm25} µg/m³
                      </td>
                      <td className="py-2.5 pr-3">
                        <AqiBadge
                          category={row.dominant_aqi_category}
                          aqi={row.avg_aqi}
                        />
                      </td>
                      <td className="py-2.5 pr-3 text-slate-300">
                        {row.pct_days_above_naaqs}%
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-slate-300">
                        {row.population_exposure_index}
                      </td>
                      <td className="py-2.5 text-slate-400">
                        {row.usable_stations}/{row.total_stations} ({row.avg_station_reliability}%)
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Alerts & AI Briefing */}
        <div className="space-y-4">
          <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Active Alerts</h2>
              <AlertTriangle className="h-4 w-4 text-amber-400" />
            </div>
            {alerts.length === 0 ? (
              <p className="text-xs text-slate-400">
                No active threshold or sensor alerts right now.
              </p>
            ) : (
              <div className="space-y-2.5">
                {alerts.slice(0, 5).map((a) => (
                  <div
                    key={a.alert_id}
                    className="rounded-lg border border-[#1e2d44] bg-[#121d2f] p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-white">
                        {a.title}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                          a.severity === "critical"
                            ? "bg-rose-500/20 text-rose-300"
                            : a.severity === "warning"
                            ? "bg-amber-500/20 text-amber-300"
                            : "bg-sky-500/20 text-sky-300"
                        }`}
                      >
                        {a.severity}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
                      {a.explanation}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">
                Latest AI Briefing
              </h2>
              <Activity className="h-4 w-4 text-emerald-400" />
            </div>
            {latest_briefing ? (
              <div className="space-y-2">
                <div className="text-xs font-semibold text-emerald-300">
                  {latest_briefing.title}
                </div>
                <p className="line-clamp-5 whitespace-pre-line text-xs text-slate-300">
                  {latest_briefing.summary_markdown}
                </p>
                <Link
                  href="/reports"
                  className="inline-block text-xs font-medium text-emerald-400 hover:text-emerald-300"
                >
                  Read full report →
                </Link>
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                No briefings generated yet. Visit{" "}
                <Link href="/reports" className="text-emerald-400 underline">
                  AI Briefings
                </Link>{" "}
                to generate one.
              </p>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
