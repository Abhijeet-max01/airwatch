"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Database, Layers, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";
import { ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface PipelineStatusResponse {
  lineage: {
    bronze_cities: number;
    bronze_stations: number;
    bronze_aq_rows: number;
    bronze_weather_rows: number;
    bronze_cams_rows: number;
    bronze_nasa_power_rows: number;
    bronze_env_events: number;
    silver_city_hours: number;
    gold_city_days: number;
    ml_anomalies: number;
    ml_forecasts: number;
    latest_aq_utc: string | null;
    latest_weather_ingested: string | null;
  } | null;
  sources: Array<{
    source_id: string;
    display_name: string;
    category: string;
    auth_type: string;
    cadence: string;
    reliability_notes: string;
    limitations: string;
    target_schema: string;
  }>;
  runs: Array<{
    run_id: string;
    job_name: string;
    source_name: string;
    started_at: string;
    duration_seconds: number | null;
    status: string;
    rows_ingested: number;
    rows_rejected: number;
    error_message: string | null;
  }>;
  dq_checks: Array<{
    check_name: string;
    layer: string;
    table_name: string;
    status: string;
    observed_value: string;
    threshold: string;
    details: string;
    run_ts: string;
  }>;
}

export default function PipelineObservatoryPage() {
  const [data, setData] = useState<PipelineStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<PipelineStatusResponse>("/api/v1/pipeline/status");
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load pipeline observatory");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingPanel label="Loading Medallion lineage, DQ checks, and run logs..." />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return null;

  const { lineage, sources, runs, dq_checks } = data;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight text-white">
          Data Engineering Observatory
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Medallion Bronze → Silver → Gold lineage, freshness SLAs, runtime data quality gates, and Prefect/CLI job execution logs.
        </p>
      </header>

      {/* Medallion Lineage Strip */}
      {lineage && (
        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-xl border border-amber-500/30 bg-[#0d1522] p-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-300">
              <Database className="h-3.5 w-3.5" /> BRONZE (Raw)
            </div>
            <div className="mt-2 text-lg font-bold text-white">
              {lineage.bronze_aq_rows.toLocaleString()} AQ
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {lineage.bronze_weather_rows.toLocaleString()} weather · {lineage.bronze_cams_rows.toLocaleString()} CAMS · {lineage.bronze_env_events} events
            </div>
          </div>
          <div className="rounded-xl border border-sky-500/30 bg-[#0d1522] p-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-sky-300">
              <Layers className="h-3.5 w-3.5" /> SILVER (Cleaned)
            </div>
            <div className="mt-2 text-lg font-bold text-white">
              {lineage.silver_city_hours.toLocaleString()} hrs
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {lineage.bronze_stations} stations scored · IST + NAQI
            </div>
          </div>
          <div className="rounded-xl border border-emerald-500/30 bg-[#0d1522] p-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
              <Layers className="h-3.5 w-3.5" /> GOLD (Marts)
            </div>
            <div className="mt-2 text-lg font-bold text-white">
              {lineage.gold_city_days.toLocaleString()} city-days
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {lineage.bronze_cities} cities · 8 dbt analytical marts
            </div>
          </div>
          <div className="rounded-xl border border-purple-500/30 bg-[#0d1522] p-4">
            <div className="text-xs font-semibold text-purple-300">ML LAYER</div>
            <div className="mt-2 text-lg font-bold text-white">
              {lineage.ml_forecasts} forecasts
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {lineage.ml_anomalies.toLocaleString()} anomalies flagged
            </div>
          </div>
          <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4">
            <div className="text-xs font-semibold text-slate-300">FRESHNESS</div>
            <div className="mt-2 text-sm font-bold text-white">
              {formatUtcDate(lineage.latest_aq_utc)}
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              Weather: {formatUtcDate(lineage.latest_weather_ingested)}
            </div>
          </div>
        </section>
      )}

      {/* Data Quality Checks */}
      <section className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
        <h2 className="mb-3 text-base font-semibold text-white">
          Automated Data Quality &amp; Freshness Checks (`ops.dq_checks`)
        </h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {dq_checks.map((c) => (
            <div
              key={c.check_name}
              className="rounded-lg border border-[#1e2d44] bg-[#121d2f] p-3.5 text-xs"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold text-white">{c.check_name}</span>
                <span
                  className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                    c.status === "pass"
                      ? "bg-emerald-500/20 text-emerald-300"
                      : c.status === "warn"
                      ? "bg-amber-500/20 text-amber-300"
                      : "bg-rose-500/20 text-rose-300"
                  }`}
                >
                  {c.status}
                </span>
              </div>
              <div className="mt-1.5 text-slate-300">
                Observed: <b>{c.observed_value}</b> · Target: {c.threshold}
              </div>
              <div className="mt-1 text-[11px] text-slate-500">{c.details}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Pipeline Execution Log */}
      <section className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
        <h2 className="mb-3 text-base font-semibold text-white">
          Pipeline Execution Audit (`ops.pipeline_runs`)
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#1e2d44] text-slate-400">
              <tr>
                <th className="py-2 pr-3">Job</th>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2 pr-3">Started</th>
                <th className="py-2 pr-3">Duration</th>
                <th className="py-2 pr-3">Ingested</th>
                <th className="py-2 pr-3">Rejected</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2d44]/60">
              {runs.map((r) => (
                <tr key={r.run_id}>
                  <td className="py-2 pr-3 font-mono font-medium text-white">{r.job_name}</td>
                  <td className="py-2 pr-3 text-slate-400">{r.source_name}</td>
                  <td className="py-2 pr-3 text-slate-400">{formatUtcDate(r.started_at)}</td>
                  <td className="py-2 pr-3 font-mono">
                    {r.duration_seconds !== null ? `${r.duration_seconds}s` : "—"}
                  </td>
                  <td className="py-2 pr-3 font-mono text-emerald-300">{r.rows_ingested}</td>
                  <td className="py-2 pr-3 font-mono text-amber-300">{r.rows_rejected}</td>
                  <td className="py-2">
                    <span className="inline-flex items-center gap-1">
                      {r.status === "succeeded" ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5 text-rose-400" />
                      )}
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Source Registry */}
      <section className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
        <h2 className="mb-3 text-base font-semibold text-white">
          Data Source Registry (`ops.source_registry`)
        </h2>
        <div className="grid gap-3 md:grid-cols-2">
          {sources.map((s) => (
            <div
              key={s.source_id}
              className="rounded-lg border border-[#1e2d44] bg-[#121d2f] p-4 text-xs"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="font-semibold text-white">{s.display_name}</div>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                  {s.cadence}
                </span>
              </div>
              <div className="mt-1 text-emerald-300">{s.category} · Auth: {s.auth_type}</div>
              <p className="mt-2 text-slate-300">{s.reliability_notes}</p>
              <p className="mt-1 text-[11px] text-slate-400">
                <b>Limitations:</b> {s.limitations}
              </p>
              <div className="mt-2 font-mono text-[11px] text-sky-300">Target: {s.target_schema}</div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
