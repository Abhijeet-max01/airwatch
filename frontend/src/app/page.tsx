"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  Clock,
  CloudRain,
  Compass,
  Flame,
  SearchCheck,
  ShieldCheck,
  Thermometer,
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
    national_avg_temp_c: number | null;
    latest_aq_utc: string | null;
    total_hourly_rows: number;
  };
  narrative: string;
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
    is_official_naqi: boolean;
    temperature_c: number | null;
    apparent_temperature_c: number | null;
    humidity_pct: number | null;
    wind_speed_ms: number | null;
    precipitation_mm: number | null;
    visibility_m: number | null;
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
  upcoming_risks: Array<{
    city: string;
    predicted_pm25: number;
    lower_ci_pm25: number;
    upper_ci_pm25: number;
    predicted_category: string;
    spike_risk_prob: number;
    risk_level: string;
  }>;
  recent_events: Array<{
    event_id: string;
    title: string;
    category: string;
    event_date_ist: string;
    nearest_city: string;
    distance_km: number;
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

  if (loading) return <LoadingPanel label="Loading national air quality & weather overview..." />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return null;

  const { kpis, narrative, leaderboard, latest_readings, alerts, upcoming_risks, recent_events, latest_briefing } = data;

  return (
    <div className="space-y-6">
      {/* Editorial Hero Summary */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="max-w-3xl space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              <Clock className="h-3.5 w-3.5" />
              Latest ground update: {formatUtcDate(kpis.latest_aq_utc)}
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              India Environmental &amp; Air Quality Command Center
            </h1>
            <p className="text-sm leading-relaxed text-slate-600">{narrative}</p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              href="/investigate"
              className="inline-flex items-center gap-2 rounded-xl bg-[#0f172a] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800"
            >
              <SearchCheck className="h-4 w-4 text-teal-300" />
              Investigate an Episode
            </Link>
            <Link
              href="/planner"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-semibold text-slate-800 transition hover:bg-slate-50"
            >
              <Compass className="h-4 w-4 text-teal-700" />
              Plan Outdoor Activity
            </Link>
          </div>
        </div>

        {/* Core KPI Strip */}
        <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="text-xs font-medium text-slate-500">Cities Monitored</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">{kpis.cities_monitored}</div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              {kpis.total_hourly_rows.toLocaleString()} clean hourly records
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="text-xs font-medium text-slate-500">Avg Fine Particles (PM2.5)</div>
            <div className="mt-1 text-2xl font-bold text-teal-800">
              {kpis.national_avg_pm25 !== null ? `${kpis.national_avg_pm25} µg/m³` : "—"}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">India 24h limit: 60 µg/m³</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="text-xs font-medium text-slate-500">Avg Temperature</div>
            <div className="mt-1 text-2xl font-bold text-sky-800">
              {kpis.national_avg_temp_c !== null ? `${kpis.national_avg_temp_c}°C` : "—"}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              {kpis.cities_above_naaqs_now} cities currently &gt; 60 µg/m³
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="text-xs font-medium text-slate-500">Active Alerts</div>
            <div className="mt-1 text-2xl font-bold text-amber-700">{kpis.active_alerts}</div>
            <div className="mt-0.5 text-[11px] text-slate-500">Air quality &amp; sensor health</div>
          </div>
        </div>
      </section>

      {/* Live City Environmental Cards (AQ + Weather combined) */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              Live City Air Quality &amp; Weather Conditions
            </h2>
            <p className="text-xs text-slate-500">
              Click any city for multi-pollutant trends, 7-day weather outlook, and nearby stations
            </p>
          </div>
          <Link
            href="/weather"
            className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-900"
          >
            Weather Intelligence <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {latest_readings.length === 0 ? (
          <EmptyPanel
            title="No city readings ingested yet"
            description="Run the AirWatch ingestion and dbt build workflows to populate live observations."
          />
        ) : (
          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {latest_readings.map((r) => {
              const st = getAqiStyle(r.aqi_category);
              return (
                <Link
                  key={r.city}
                  href={`/cities/${encodeURIComponent(r.city)}`}
                  className="group rounded-2xl border border-slate-200 bg-white p-4 shadow-xs transition hover:border-teal-600/40 hover:shadow-md"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-sm font-bold text-slate-900 group-hover:text-teal-800">
                        {r.city}
                      </div>
                      <div className="text-[11px] text-slate-500">{r.state}</div>
                    </div>
                    <AqiBadge
                      category={r.aqi_category}
                      aqi={r.aqi_value}
                      isEstimate={!r.is_official_naqi}
                    />
                  </div>

                  <div className="mt-3 flex items-baseline gap-1.5">
                    <span className="text-2xl font-bold" style={{ color: st.hex }}>
                      {r.pm25}
                    </span>
                    <span className="text-xs text-slate-500">µg/m³ PM2.5</span>
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-1.5 border-t border-slate-100 pt-2.5 text-[11px] text-slate-600">
                    <div className="flex items-center gap-1">
                      <Thermometer className="h-3 w-3 text-sky-600" />
                      {r.temperature_c ?? "—"}°C
                      {r.apparent_temperature_c !== null ? ` (feels ${r.apparent_temperature_c}°)` : ""}
                    </div>
                    <div className="flex items-center gap-1">
                      <Wind className="h-3 w-3 text-teal-700" />
                      {r.wind_speed_ms ?? "—"} m/s
                    </div>
                    <div className="flex items-center gap-1">
                      <CloudRain className="h-3 w-3 text-indigo-600" />
                      {r.humidity_pct ?? "—"}% RH · {r.precipitation_mm ?? 0} mm
                    </div>
                    <div>
                      Mix layer: {r.boundary_layer_height_m ?? "—"} m
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      {/* Upcoming Risks + Alerts + Events */}
      <section className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                30-Day City Environmental Burden &amp; Network Health
              </h2>
              <p className="text-xs text-slate-500">
                Computed from cleaned station observations after frozen-sensor and anomaly removal
              </p>
            </div>
            <ShieldCheck className="h-5 w-5 text-teal-700" />
          </div>

          {leaderboard.length === 0 ? (
            <EmptyPanel
              title="Leaderboard awaiting analytical models"
              description="Data populates automatically after dbt builds the analytical layer."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2 pr-3">#</th>
                    <th className="py-2 pr-3">City</th>
                    <th className="py-2 pr-3">Avg PM2.5</th>
                    <th className="py-2 pr-3">Avg AQI</th>
                    <th className="py-2 pr-3">Days &gt; 60 µg/m³</th>
                    <th className="py-2">Usable Sensors</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {leaderboard.map((row) => (
                    <tr key={row.city} className="hover:bg-slate-50">
                      <td className="py-2.5 pr-3 font-mono text-slate-500">
                        {row.pollution_rank}
                      </td>
                      <td className="py-2.5 pr-3 font-semibold text-slate-900">
                        <Link
                          href={`/cities/${encodeURIComponent(row.city)}`}
                          className="hover:text-teal-700 hover:underline"
                        >
                          {row.city}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-3 font-medium text-slate-700">
                        {row.avg_pm25} µg/m³
                      </td>
                      <td className="py-2.5 pr-3">
                        <AqiBadge
                          category={row.dominant_aqi_category}
                          aqi={row.avg_aqi}
                        />
                      </td>
                      <td className="py-2.5 pr-3 text-slate-700">
                        {row.pct_days_above_naaqs}%
                      </td>
                      <td className="py-2.5 text-slate-600">
                        {row.usable_stations}/{row.total_stations} ({row.avg_station_reliability}%)
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right Rail: Upcoming Forecast Risks, Alerts & Events */}
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">Upcoming 24h Risks</h2>
              <Link href="/ml" className="text-xs font-semibold text-teal-700 hover:underline">
                Forecasts →
              </Link>
            </div>
            {upcoming_risks.length === 0 ? (
              <p className="text-xs text-slate-500">No elevated 24h pollution spike risks predicted.</p>
            ) : (
              <div className="space-y-2">
                {upcoming_risks.slice(0, 4).map((f) => (
                  <div
                    key={f.city}
                    className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2.5 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-slate-900">{f.city}</div>
                      <div className="text-[11px] text-slate-500">
                        Est. {f.predicted_pm25} µg/m³ ({f.lower_ci_pm25}–{f.upper_ci_pm25})
                      </div>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        f.risk_level === "High"
                          ? "bg-rose-100 text-rose-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {f.risk_level} ({Math.round((f.spike_risk_prob || 0) * 100)}%)
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">Active Alerts</h2>
              <AlertTriangle className="h-4 w-4 text-amber-600" />
            </div>
            {alerts.length === 0 ? (
              <p className="text-xs text-slate-500">No active alerts.</p>
            ) : (
              <div className="space-y-2">
                {alerts.slice(0, 4).map((a) => (
                  <div key={a.alert_id} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-900">{a.title}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                          a.severity === "critical"
                            ? "bg-rose-100 text-rose-800"
                            : a.severity === "warning"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-sky-100 text-sky-800"
                        }`}
                      >
                        {a.severity}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed text-slate-600">{a.explanation}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">Nearby Events &amp; Briefings</h2>
              <Flame className="h-4 w-4 text-orange-600" />
            </div>
            {recent_events.length > 0 && (
              <div className="mb-3 space-y-1.5 border-b border-slate-100 pb-3 text-xs">
                {recent_events.slice(0, 2).map((e) => (
                  <div key={e.event_id} className="text-slate-700">
                    <span className="font-semibold">{e.title}</span> · {e.distance_km} km from {e.nearest_city}
                  </div>
                ))}
              </div>
            )}
            {latest_briefing && (
              <div className="space-y-1.5">
                <div className="text-xs font-semibold text-teal-800">{latest_briefing.title}</div>
                <p className="line-clamp-3 whitespace-pre-line text-xs text-slate-600">
                  {latest_briefing.summary_markdown}
                </p>
                <Link href="/reports" className="inline-block text-xs font-semibold text-teal-700 hover:underline">
                  Read full briefing →
                </Link>
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
