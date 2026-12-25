"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, AlertTriangle, Award, Cpu, Layers, LineChart as LineIcon } from "lucide-react";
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

import { AqiBadge } from "@/components/AqiBadge";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";

interface ForecastRow {
  city: string;
  horizon_hours: number;
  issued_at: string;
  target_ts_utc: string;
  model_name: string;
  predicted_pm25: number;
  lower_ci_pm25: number;
  upper_ci_pm25: number;
  predicted_aqi: number | null;
  predicted_category: string | null;
  spike_risk_prob: number | null;
  risk_level: string | null;
  top_drivers: string[] | null;
}

interface ModelRunRow {
  model_run_id: string;
  model_name: string;
  task_type: string;
  horizon_hours: number | null;
  n_train_rows: number;
  n_val_rows: number;
  rmse: number | null;
  mae: number | null;
  r2: number | null;
  baseline_rmse: number | null;
  baseline_mae: number | null;
  f1_score: number | null;
  roc_auc: number | null;
  is_champion: boolean;
  created_at: string;
}

interface RegimeRow {
  city: string;
  cluster_id: number;
  regime_label: string;
  avg_pm25: number;
  avg_wind_ms: number;
  avg_pblh_m: number;
  diurnal_amplitude: number;
  naaqs_exceedance_pct: number;
  summary: string;
}

interface AnomalyRow {
  location_id: number;
  station_name: string;
  city: string;
  parameter: string;
  ts_utc: string;
  value: number;
  rolling_median: number | null;
  robust_z: number | null;
  anomaly_reason: string | null;
}

interface BacktestRow {
  city: string;
  horizon_hours: number;
  model_name: string;
  target_ts_utc: string;
  actual_pm25: number;
  predicted_pm25: number;
  baseline_pm25: number | null;
  abs_error: number;
}

interface MonitoringRow {
  horizon_hours: number;
  model_name: string;
  evaluated_points: number;
  realized_mae: number | null;
  baseline_mae: number | null;
}

interface MLOverviewResponse {
  forecasts: ForecastRow[];
  model_runs: ModelRunRow[];
  regimes: RegimeRow[];
  anomalies: AnomalyRow[];
  backtests: BacktestRow[];
  monitoring: MonitoringRow[];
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

export default function MLInsightsPage() {
  const [selectedCity, setSelectedCity] = useState("Delhi");
  const [horizonFilter, setHorizonFilter] = useState<number>(24);
  const [showTech, setShowTech] = useState(false);
  const [data, setData] = useState<MLOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadML = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<MLOverviewResponse>(
        `/api/v1/ml/overview?city=${encodeURIComponent(selectedCity)}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load ML forecasts and metrics.");
    } finally {
      setLoading(false);
    }
  }, [selectedCity]);

  useEffect(() => {
    loadML();
  }, [loadML]);

  const horizons = useMemo(() => {
    const set = new Set((data?.forecasts || []).map((f) => f.horizon_hours));
    return set.size ? Array.from(set).sort((a, b) => a - b) : [1, 6, 24, 48, 72];
  }, [data]);

  const horizonForecasts = useMemo(() => {
    return (data?.forecasts || []).filter((f) => f.horizon_hours === horizonFilter);
  }, [data, horizonFilter]);

  const backtestSeries = useMemo(() => {
    return (data?.backtests || []).map((b) => ({
      time: formatUtcDate(b.target_ts_utc),
      actual: b.actual_pm25,
      predicted: b.predicted_pm25,
      baseline: b.baseline_pm25,
    }));
  }, [data]);

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-800">
              <Cpu className="h-3.5 w-3.5" />
              Weather-Aware Forecasting & Anomaly Detection
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              Predictions & Model Performance
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Multi-horizon fine-particle forecasts (1h to 72h), honest actual-vs-predicted
              validation against simple persistence baselines, environmental condition patterns, and
              automated sensor checks.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <select
              value={selectedCity}
              onChange={(e) => setSelectedCity(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-700 focus:outline-none"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  Backtest City: {c}
                </option>
              ))}
            </select>

            <button
              onClick={() => setShowTech((v) => !v)}
              className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              {showTech ? "Plain-Language View" : "Show Technical Metrics"}
            </button>
          </div>
        </div>
      </section>

      {loading ? (
        <LoadingPanel label="Loading multi-horizon forecasts, backtests, and anomaly logs..." />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadML} />
      ) : !data ? (
        <EmptyPanel
          title="No ML outputs available"
          description="Run train-ml and predict-ml pipelines to populate model predictions."
        />
      ) : (
        <>
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  City Forecasts (+{horizonFilter} Hours Ahead)
                </h2>
                <p className="text-xs text-slate-500">
                  Predictions include an 80% expected uncertainty interval — never a guaranteed
                  outcome
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {horizons.map((h) => (
                  <button
                    key={h}
                    onClick={() => setHorizonFilter(h)}
                    className={`rounded-lg border px-2.5 py-1 text-xs font-semibold transition ${
                      horizonFilter === h
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    +{h}h
                  </button>
                ))}
              </div>
            </div>

            {horizonForecasts.length === 0 ? (
              <p className="text-sm text-slate-500">No forecasts for +{horizonFilter}h yet.</p>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
                {horizonForecasts.map((f) => (
                  <div
                    key={`${f.city}-${f.horizon_hours}`}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-base font-bold text-slate-900">{f.city}</h3>
                        <p className="text-[11px] text-slate-500">
                          Target: {formatUtcDate(f.target_ts_utc)}
                          {showTech ? ` · ${f.model_name}` : ""}
                        </p>
                      </div>
                      <AqiBadge category={f.predicted_category} aqi={f.predicted_aqi} />
                    </div>

                    <div className="mt-3 flex items-baseline justify-between">
                      <div>
                        <span className="text-2xl font-bold text-slate-900">
                          {f.predicted_pm25.toFixed(1)}
                        </span>
                        <span className="ml-1 text-xs text-slate-500">µg/m³</span>
                      </div>
                      <span className="text-xs font-medium text-slate-600">
                        Range: {f.lower_ci_pm25.toFixed(0)}–{f.upper_ci_pm25.toFixed(0)}
                      </span>
                    </div>

                    <div className="mt-2 flex items-center justify-between text-xs text-slate-600">
                      <span>Spike Risk: {f.risk_level || "Normal"}</span>
                      {f.spike_risk_prob !== null && (
                        <span>{(f.spike_risk_prob * 100).toFixed(0)}% prob.</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex items-center gap-2">
              <LineIcon className="h-4 w-4 text-teal-700" />
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Actual vs. Predicted Backtest — {selectedCity} (+24h Out-of-Sample)
                </h2>
                <p className="text-xs text-slate-500">
                  Chronological validation comparing our champion model against actual observations
                  and persistence (yesterday-equals-today)
                </p>
              </div>
            </div>

            {backtestSeries.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={backtestSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="time" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="actual"
                      name="Actual Observed PM2.5"
                      stroke="#0f172a"
                      strokeWidth={2.2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="predicted"
                      name="Model Prediction (+24h)"
                      stroke="#0f766e"
                      strokeWidth={2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="baseline"
                      name="Persistence Baseline"
                      stroke="#94a3b8"
                      strokeWidth={1.6}
                      strokeDasharray="4 4"
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-sm text-slate-500">
                Chronological backtest series is being populated for {selectedCity}.
              </p>
            )}
          </section>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Award className="h-4 w-4 text-teal-700" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    Forecasting Accuracy & Baseline Benchmarks
                  </h2>
                  <p className="text-xs text-slate-500">
                    {showTech
                      ? "Chronological walk-forward RMSE / MAE / R² vs persistence baseline"
                      : "Average prediction error compared to simply guessing recent readings"}
                  </p>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 font-semibold uppercase tracking-wide text-slate-500">
                      <th className="pb-2 pr-3">Model / Horizon</th>
                      <th className="pb-2 pr-3">
                        {showTech ? "MAE / RMSE" : "Avg Prediction Error"}
                      </th>
                      <th className="pb-2 pr-3">
                        {showTech ? "Baseline RMSE" : "Baseline Error"}
                      </th>
                      <th className="pb-2">Champion</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.model_runs
                      .filter((m) => m.task_type === "regression")
                      .slice(0, 12)
                      .map((m) => (
                        <tr key={m.model_run_id}>
                          <td className="py-2 pr-3 font-medium text-slate-900">
                            {m.model_name.replace(/_/g, " ")}{" "}
                            {m.horizon_hours ? `(+${m.horizon_hours}h)` : ""}
                          </td>
                          <td className="py-2 pr-3 text-slate-700">
                            {showTech
                              ? `${m.mae?.toFixed(1) ?? "—"} / ${m.rmse?.toFixed(1) ?? "—"}`
                              : `±${m.mae?.toFixed(1) ?? "—"} µg/m³`}
                          </td>
                          <td className="py-2 pr-3 text-slate-500">
                            {showTech
                              ? m.baseline_rmse?.toFixed(1) ?? "—"
                              : `±${m.baseline_mae?.toFixed(1) ?? "—"} µg/m³`}
                          </td>
                          <td className="py-2">
                            {m.is_champion ? (
                              <span className="rounded-full bg-teal-50 px-2 py-0.5 font-semibold text-teal-800">
                                Active
                              </span>
                            ) : (
                              <span className="text-slate-400">Challenger</span>
                            )}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Layers className="h-4 w-4 text-sky-700" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    City Environmental Condition Patterns
                  </h2>
                  <p className="text-xs text-slate-500">
                    Cities grouped by pollution load, wind dispersion, and daily mixing behaviour
                  </p>
                </div>
              </div>

              <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
                {data.regimes.map((r) => (
                  <div
                    key={r.city}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-bold text-slate-900">{r.city}</span>
                      <span className="rounded-full border border-sky-200 bg-sky-50 px-2.5 py-0.5 font-semibold text-sky-900">
                        {r.regime_label}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-600">{r.summary}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Unusual Readings & Sensor Checks ({data.anomalies.length})
                </h2>
                <p className="text-xs text-slate-500">
                  Automated screening for sudden pollution spikes, flat-lined sensors, or
                  statistical outliers
                </p>
              </div>
            </div>

            {data.anomalies.length === 0 ? (
              <p className="text-sm text-slate-500">No active sensor anomalies detected.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 font-semibold uppercase tracking-wide text-slate-500">
                      <th className="pb-2 pr-3">City / Station</th>
                      <th className="pb-2 pr-3">Reading</th>
                      <th className="pb-2 pr-3">Recent Median</th>
                      <th className="pb-2 pr-3">Finding</th>
                      <th className="pb-2">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.anomalies.slice(0, 15).map((a, idx) => (
                      <tr key={`${a.location_id}-${a.ts_utc}-${idx}`}>
                        <td className="py-2 pr-3">
                          <span className="font-semibold text-slate-900">{a.city}</span> ·{" "}
                          <span className="text-slate-600">{a.station_name}</span>
                        </td>
                        <td className="py-2 pr-3 font-semibold text-rose-700">
                          {a.value?.toFixed(1)} µg/m³
                        </td>
                        <td className="py-2 pr-3 text-slate-600">
                          {a.rolling_median?.toFixed(1) ?? "—"} µg/m³
                        </td>
                        <td className="py-2 pr-3 text-slate-700">
                          <span className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 font-medium text-amber-900">
                            <Activity className="h-3 w-3" />
                            {a.anomaly_reason || "Statistical outlier"}
                          </span>
                        </td>
                        <td className="py-2 text-slate-500">{formatUtcDate(a.ts_utc)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
