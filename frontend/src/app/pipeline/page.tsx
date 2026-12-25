"use client";

import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  GitBranch,
  Server,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";
import { API_BASE_URL, apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";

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
  };
  sources: {
    source_id: string;
    source_name: string;
    category: string;
    cadence: string;
    last_status: string | null;
    last_success_at: string | null;
    notes: string | null;
  }[];
  runs: {
    run_id: string;
    job_name: string;
    source_name: string;
    started_at: string;
    duration_seconds: number | null;
    status: string;
    rows_ingested: number;
    rows_rejected: number;
    error_message: string | null;
  }[];
  dq_checks: {
    check_name: string;
    layer: string;
    table_name: string;
    status: string;
    observed_value: string;
    threshold: string;
    details: string | null;
    run_ts: string;
  }[];
  stations: {
    location_id: number;
    station_name: string;
    city: string;
    agency: string | null;
    readings: number;
    coverage: number | null;
    reliability_score: number | null;
    is_usable: boolean;
    quality_note: string | null;
    last_reading: string | null;
  }[];
}

interface DictionaryResponse {
  timezone_standard: string;
  attribution: string;
  fields: {
    field: string;
    layer: string;
    unit: string;
    description: string;
    source: string;
  }[];
}

const EXPORT_DATASETS = [
  { id: "daily", label: "Daily City Summary (30d)" },
  { id: "hourly", label: "Hourly City Observations" },
  { id: "stations", label: "Station Reliability Registry" },
  { id: "events", label: "NASA EONET Hazard Intersections" },
  { id: "forecasts", label: "Multi-Horizon ML Forecasts" },
  { id: "model_runs", label: "ML Evaluation Benchmarks" },
];

export default function PipelineObservatoryPage() {
  const [data, setData] = useState<PipelineStatusResponse | null>(null);
  const [dict, setDict] = useState<DictionaryResponse | null>(null);
  const [showTechnical, setShowTechnical] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statusRes, dictRes] = await Promise.all([
        apiFetch<PipelineStatusResponse>("/api/v1/pipeline/status"),
        apiFetch<DictionaryResponse>("/api/v1/export/dictionary"),
      ]);
      setData(statusRes);
      setDict(dictRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load pipeline observatory.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const passingDq = (data?.dq_checks || []).filter((c) => c.status === "pass").length;
  const totalDq = (data?.dq_checks || []).length;
  const healthySources = (data?.sources || []).filter((s) => s.last_status === "success").length;

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-800">
              <Server className="h-3.5 w-3.5" />
              Data Freshness, Quality & Open Exports
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              Data Observatory & Open Research Exports
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Monitor live external feed freshness, automated data-quality gates, Medallion
              warehouse lineage, and download standardized CSV or JSON datasets.
            </p>
          </div>

          <button
            onClick={() => setShowTechnical((v) => !v)}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            {showTechnical ? "Show Reader Summary" : "Expand Data Engineering Logs"}
          </button>
        </div>
      </section>

      {loading ? (
        <LoadingPanel label="Inspecting data sources, quality gates, and pipeline history..." />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadStatus} />
      ) : !data ? (
        <EmptyPanel
          title="Pipeline telemetry unavailable"
          description="Verify backend database connectivity."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Connected Data Sources</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {healthySources}/{data.sources.length}
              </p>
              <p className="mt-1 text-xs text-slate-500">Feeds with verified recent sync</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Data Quality Gates</p>
              <p className="mt-1 text-2xl font-bold text-teal-800">
                {passingDq}/{totalDq} Passing
              </p>
              <p className="mt-1 text-xs text-slate-500">Freshness, null & range validation</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Ground Measurements</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {data.lineage.bronze_aq_rows.toLocaleString()}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Latest reading: {formatUtcDate(data.lineage.latest_aq_utc)}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Weather & Forecast Rows</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {data.lineage.bronze_weather_rows.toLocaleString()}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Synced: {formatUtcDate(data.lineage.latest_weather_ingested)}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Database className="h-4 w-4 text-teal-700" />
                <h2 className="text-base font-semibold text-slate-900">External Data Sources</h2>
              </div>
              <div className="space-y-2.5">
                {data.sources.map((src) => {
                  const ok = src.last_status === "success";
                  return (
                    <div
                      key={src.source_id}
                      className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-slate-900">{src.source_name}</p>
                        <p className="text-slate-500">
                          {src.category} · {src.cadence}
                        </p>
                        {src.notes && <p className="mt-1 text-[11px] text-slate-500">{src.notes}</p>}
                      </div>
                      <div className="text-right">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold ${
                            ok
                              ? "bg-emerald-50 text-emerald-800"
                              : src.last_status === "failed"
                              ? "bg-rose-50 text-rose-800"
                              : "bg-amber-50 text-amber-800"
                          }`}
                        >
                          {ok ? (
                            <CheckCircle2 className="h-3 w-3" />
                          ) : (
                            <XCircle className="h-3 w-3" />
                          )}
                          {src.last_status || "Pending"}
                        </span>
                        <p className="mt-1 text-[11px] text-slate-400">
                          {formatUtcDate(src.last_success_at)}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-teal-700" />
                <h2 className="text-base font-semibold text-slate-900">
                  Automated Data Quality Checks
                </h2>
              </div>
              <div className="space-y-2.5">
                {data.dq_checks.map((dq) => {
                  const pass = dq.status === "pass";
                  return (
                    <div
                      key={dq.check_name}
                      className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-slate-900">
                          {dq.check_name.replace(/_/g, " ")}
                        </p>
                        <p className="text-slate-500">
                          {dq.details || `Target: ${dq.threshold}`}
                        </p>
                      </div>
                      <div className="text-right">
                        <span
                          className={`rounded-full px-2 py-0.5 font-semibold uppercase ${
                            pass
                              ? "bg-emerald-50 text-emerald-800"
                              : "bg-rose-50 text-rose-800"
                          }`}
                        >
                          {dq.status}
                        </span>
                        <p className="mt-1 font-medium text-slate-700">{dq.observed_value}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="h-4 w-4 text-sky-700" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    Open Data Exports (CSV & JSON)
                  </h2>
                  <p className="text-xs text-slate-500">
                    {dict?.attribution || "Standardized datasets ready for research and analysis."}
                  </p>
                </div>
              </div>
              {dict && <span className="text-[11px] text-slate-500">{dict.timezone_standard}</span>}
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
              {EXPORT_DATASETS.map((ds) => (
                <div
                  key={ds.id}
                  className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
                >
                  <span className="text-xs font-semibold text-slate-900">{ds.label}</span>
                  <div className="flex items-center gap-1.5">
                    <a
                      href={`${API_BASE_URL}/api/v1/export/data?dataset=${ds.id}&format=csv`}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-800 hover:bg-slate-100"
                    >
                      <Download className="h-3 w-3" />
                      CSV
                    </a>
                    <a
                      href={`${API_BASE_URL}/api/v1/export/data?dataset=${ds.id}&format=json`}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-800 hover:bg-slate-100"
                    >
                      JSON
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {showTechnical && (
            <div className="space-y-6">
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="mb-3 flex items-center gap-2">
                  <GitBranch className="h-4 w-4 text-teal-700" />
                  <h2 className="text-base font-semibold text-slate-900">
                    Medallion Warehouse Lineage & Execution History
                  </h2>
                </div>

                <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">Bronze (Raw)</p>
                    <p className="font-bold text-slate-900">
                      {(
                        data.lineage.bronze_aq_rows +
                        data.lineage.bronze_weather_rows +
                        data.lineage.bronze_cams_rows
                      ).toLocaleString()}{" "}
                      rows
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">Silver (Validated City-Hours)</p>
                    <p className="font-bold text-slate-900">
                      {data.lineage.silver_city_hours.toLocaleString()} rows
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">Gold (City-Days Mart)</p>
                    <p className="font-bold text-slate-900">
                      {data.lineage.gold_city_days.toLocaleString()} rows
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <p className="text-slate-500">ML Predictions & Anomalies</p>
                    <p className="font-bold text-slate-900">
                      {data.lineage.ml_forecasts} / {data.lineage.ml_anomalies}
                    </p>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full min-w-[700px] text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 font-semibold uppercase tracking-wide text-slate-500">
                        <th className="pb-2 pr-3">Job / Source</th>
                        <th className="pb-2 pr-3">Status</th>
                        <th className="pb-2 pr-3">Ingested / Rejected</th>
                        <th className="pb-2 pr-3">Duration</th>
                        <th className="pb-2">Started</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.runs.slice(0, 15).map((r) => (
                        <tr key={r.run_id}>
                          <td className="py-2 pr-3">
                            <span className="font-semibold text-slate-900">{r.job_name}</span>
                            <div className="text-[11px] text-slate-500">{r.source_name}</div>
                            {r.error_message && (
                              <div className="text-[11px] text-rose-700">{r.error_message}</div>
                            )}
                          </td>
                          <td className="py-2 pr-3">
                            <span
                              className={`rounded-full px-2 py-0.5 font-semibold uppercase ${
                                r.status === "success"
                                  ? "bg-emerald-50 text-emerald-800"
                                  : r.status === "failed"
                                  ? "bg-rose-50 text-rose-800"
                                  : "bg-amber-50 text-amber-800"
                              }`}
                            >
                              {r.status}
                            </span>
                          </td>
                          <td className="py-2 pr-3 text-slate-700">
                            +{r.rows_ingested.toLocaleString()} / -{r.rows_rejected}
                          </td>
                          <td className="py-2 pr-3 text-slate-600">
                            {r.duration_seconds !== null ? `${r.duration_seconds.toFixed(1)}s` : "—"}
                          </td>
                          <td className="py-2 text-slate-500">{formatUtcDate(r.started_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              {dict && (
                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                  <h2 className="mb-3 text-base font-semibold text-slate-900">
                    Data Dictionary & Measurement Standards
                  </h2>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 font-semibold uppercase tracking-wide text-slate-500">
                          <th className="pb-2 pr-3">Field</th>
                          <th className="pb-2 pr-3">Unit</th>
                          <th className="pb-2 pr-3">Definition</th>
                          <th className="pb-2">Source</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {dict.fields.map((f) => (
                          <tr key={f.field}>
                            <td className="py-2 pr-3 font-mono font-semibold text-slate-900">
                              {f.field}
                            </td>
                            <td className="py-2 pr-3 text-slate-600">{f.unit}</td>
                            <td className="py-2 pr-3 text-slate-700">{f.description}</td>
                            <td className="py-2 text-slate-500">{f.source}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
