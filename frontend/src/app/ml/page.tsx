"use client";

import { useCallback, useEffect, useState } from "react";
import { BrainCircuit, ShieldAlert, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";
import { AqiBadge } from "@/components/AqiBadge";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface MLOverviewResponse {
  forecasts: Array<{
    city: string;
    horizon_hours: number;
    target_ts_utc: string;
    model_name: string;
    predicted_pm25: number;
    lower_ci_pm25: number;
    upper_ci_pm25: number;
    predicted_aqi: number;
    predicted_category: string;
    spike_risk_prob: number | null;
    risk_level: string;
    top_drivers: Array<{ feature: string; importance: number }>;
  }>;
  model_runs: Array<{
    model_run_id: string;
    model_name: string;
    task_type: string;
    horizon_hours: number | null;
    n_train_rows: number | null;
    rmse: number | null;
    mae: number | null;
    r2: number | null;
    baseline_rmse: number | null;
    f1_score: number | null;
    roc_auc: number | null;
    is_champion: boolean;
    created_at: string;
  }>;
  regimes: Array<{
    city: string;
    cluster_id: number;
    regime_label: string;
    avg_pm25: number;
    avg_wind_ms: number | null;
    avg_pblh_m: number | null;
    naaqs_exceedance_pct: number;
    summary: string;
  }>;
  anomalies: Array<{
    location_id: number;
    station_name: string;
    city: string;
    parameter: string;
    ts_utc: string;
    value: number;
    rolling_median: number | null;
    robust_z: number | null;
    anomaly_reason: string | null;
  }>;
}

export default function MLPage() {
  const [data, setData] = useState<MLOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<MLOverviewResponse>("/api/v1/ml/overview");
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load ML telemetry");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) return <LoadingPanel label="Loading ML forecasts, model benchmarks, and anomalies..." />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;
  if (!data) return null;

  const forecasts24 = data.forecasts.filter((f) => f.horizon_hours === 24);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight text-white">
          Machine Learning &amp; Predictive Intelligence
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Walk-forward chronological forecasts with 80% empirical confidence bands, baseline RMSE benchmarks, KMeans pollution regimes, and anomaly logs.
        </p>
      </header>

      {/* 24h Forecasts */}
      <section className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
        <div className="mb-3 flex items-center gap-2">
          <BrainCircuit className="h-5 w-5 text-emerald-400" />
          <h2 className="text-base font-semibold text-white">24-Hour City PM2.5 &amp; Spike Risk Forecasts</h2>
        </div>
        {forecasts24.length === 0 ? (
          <EmptyPanel
            title="No ML forecasts issued yet"
            description="Run `airwatch train-ml` and `airwatch predict-ml` after data backfill."
          />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {forecasts24.map((f) => (
              <div
                key={`${f.city}-${f.horizon_hours}`}
                className="rounded-xl border border-[#1e2d44] bg-[#121d2f] p-4"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <div className="text-sm font-bold text-white">{f.city}</div>
                    <div className="text-[11px] text-slate-400">
                      Target: {formatUtcDate(f.target_ts_utc)} · {f.model_name}
                    </div>
                  </div>
                  <AqiBadge category={f.predicted_category} aqi={f.predicted_aqi} />
                </div>
                <div className="mt-3 text-xl font-bold text-emerald-300">
                  {f.predicted_pm25} µg/m³{" "}
                  <span className="text-xs font-normal text-slate-400">
                    ({f.lower_ci_pm25}–{f.upper_ci_pm25})
                  </span>
                </div>
                <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
                  <span>NAAQS Spike Risk: {f.risk_level}</span>
                  <span>
                    {f.spike_risk_prob !== null ? `${Math.round(f.spike_risk_prob * 100)}% prob` : "—"}
                  </span>
                </div>
                {f.top_drivers?.length > 0 && (
                  <div className="mt-2 border-t border-[#1e2d44] pt-2 text-[11px] text-slate-400">
                    Top drivers: {f.top_drivers.slice(0, 3).map((d) => d.feature).join(", ")}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Model Benchmarks & Regimes */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
          <div className="mb-3 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-sky-400" />
            <h2 className="text-base font-semibold text-white">Walk-Forward Model Benchmarks</h2>
          </div>
          {data.model_runs.length === 0 ? (
            <EmptyPanel
              title="No evaluation runs logged"
              description="Training logs validation RMSE/MAE/R² vs. persistence baseline in ml.model_runs."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#1e2d44] text-slate-400">
                  <tr>
                    <th className="py-2 pr-2">Model</th>
                    <th className="py-2 pr-2">Task</th>
                    <th className="py-2 pr-2">RMSE / F1</th>
                    <th className="py-2 pr-2">Baseline</th>
                    <th className="py-2">Champion</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1e2d44]/60">
                  {data.model_runs.map((m) => (
                    <tr key={m.model_run_id}>
                      <td className="py-2 pr-2 font-medium text-white">{m.model_name}</td>
                      <td className="py-2 pr-2 text-slate-400">
                        {m.task_type} {m.horizon_hours ? `(${m.horizon_hours}h)` : ""}
                      </td>
                      <td className="py-2 pr-2 font-mono text-emerald-300">
                        {m.rmse !== null ? `${m.rmse} RMSE` : m.f1_score !== null ? `${m.f1_score} F1` : "—"}
                      </td>
                      <td className="py-2 pr-2 font-mono text-slate-400">
                        {m.baseline_rmse !== null ? `${m.baseline_rmse}` : m.roc_auc !== null ? `AUC ${m.roc_auc}` : "—"}
                      </td>
                      <td className="py-2">
                        {m.is_champion ? (
                          <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-[10px] font-bold text-emerald-300">
                            CHAMPION
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
          <h2 className="mb-3 text-base font-semibold text-white">
            KMeans City Pollution Regimes
          </h2>
          {data.regimes.length === 0 ? (
            <EmptyPanel
              title="No regime clusters yet"
              description="Run `airwatch predict-ml` to cluster cities by PM2.5, wind, PBLH, and diurnal range."
            />
          ) : (
            <div className="space-y-2.5">
              {data.regimes.map((r) => (
                <div
                  key={r.city}
                  className="rounded-lg border border-[#1e2d44] bg-[#121d2f] p-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-white">{r.city}</span>
                    <span className="rounded-full bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-medium text-sky-300">
                      {r.regime_label}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-400">{r.summary}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Anomaly Detection Feed */}
      <section className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
        <div className="mb-3 flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-rose-400" />
          <h2 className="text-base font-semibold text-white">
            Detected Sensor &amp; Pollution Anomalies (Hampel + Stuck + Isolation Forest)
          </h2>
        </div>
        {data.anomalies.length === 0 ? (
          <p className="text-xs text-slate-400">No flagged anomalies in recent window.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#1e2d44] text-slate-400">
                <tr>
                  <th className="py-2 pr-3">City</th>
                  <th className="py-2 pr-3">Station</th>
                  <th className="py-2 pr-3">Time (UTC)</th>
                  <th className="py-2 pr-3">Reported</th>
                  <th className="py-2 pr-3">Local Median</th>
                  <th className="py-2">Detector Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1e2d44]/60">
                {data.anomalies.slice(0, 20).map((a, idx) => (
                  <tr key={`${a.location_id}-${a.ts_utc}-${idx}`}>
                    <td className="py-2 pr-3 font-medium text-white">{a.city}</td>
                    <td className="py-2 pr-3 text-slate-300">{a.station_name}</td>
                    <td className="py-2 pr-3 text-slate-400">{formatUtcDate(a.ts_utc)}</td>
                    <td className="py-2 pr-3 font-mono text-rose-300">{a.value}</td>
                    <td className="py-2 pr-3 font-mono text-slate-300">
                      {a.rolling_median ? a.rolling_median.toFixed(1) : "—"}
                    </td>
                    <td className="py-2">
                      <span className="rounded bg-rose-500/15 px-2 py-0.5 text-[11px] text-rose-300">
                        {a.anomaly_reason || "flagged"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
