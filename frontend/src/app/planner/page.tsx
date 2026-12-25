"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  Clock,
  CloudRain,
  Compass,
  Info,
  ShieldCheck,
  Sun,
  Thermometer,
  Wind,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { AqiBadge } from "@/components/AqiBadge";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";

interface ActivityWindow {
  ts_ist: string;
  hour_ist: number;
  estimated_pm25: number;
  temperature_c: number | null;
  feels_like_c: number | null;
  rain_prob_pct: number | null;
  wind_speed_ms: number | null;
  uv_index: number | null;
  suitability: string;
  concerns: string[];
  burden_score: number;
}

interface PlannerResponse {
  city: string;
  activity: string;
  exertion_profile: string;
  current_conditions: {
    ts_ist: string;
    pm25: number | null;
    pm10: number | null;
    aqi_value: number | null;
    aqi_category: string | null;
    is_official_naqi: boolean | null;
    temperature_c: number | null;
    apparent_temperature_c: number | null;
    humidity_pct: number | null;
    wind_speed_ms: number | null;
    uv_index: number | null;
  } | null;
  best_daytime_windows: ActivityWindow[];
  hourly_outlook: ActivityWindow[];
  cleaner_reference_cities: {
    city: string;
    avg_pm25: number | null;
    dominant_aqi_category: string | null;
  }[];
  precautions: string[];
  disclaimer: string;
}

const ACTIVITIES = [
  { id: "walking", label: "Walking", note: "Light breathing rate" },
  { id: "running", label: "Running / Jogging", note: "High breathing rate" },
  { id: "cycling", label: "Cycling", note: "Moderate-high exertion" },
  { id: "outdoor_sports", label: "Outdoor Sports", note: "Sustained high exertion" },
  { id: "travelling", label: "Commuting / Travelling", note: "Transit exposure" },
  { id: "outdoor_work", label: "Outdoor Work", note: "Prolonged duration" },
];

const FALLBACK_CITIES = [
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

function suitabilityStyle(tier: string): string {
  if (tier.startsWith("Favourable")) {
    return "border-emerald-200 bg-emerald-50 text-emerald-800";
  }
  if (tier.startsWith("Moderate")) {
    return "border-amber-200 bg-amber-50 text-amber-800";
  }
  if (tier.startsWith("Caution")) {
    return "border-orange-200 bg-orange-50 text-orange-800";
  }
  return "border-rose-200 bg-rose-50 text-rose-800";
}

export default function PlannerPage() {
  const [cities, setCities] = useState<string[]>(FALLBACK_CITIES);
  const [selectedCity, setSelectedCity] = useState("Delhi");
  const [selectedActivity, setSelectedActivity] = useState("running");
  const [data, setData] = useState<PlannerResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ cities: { city: string }[] }>("/api/v1/cities")
      .then((res) => {
        if (res.cities?.length) {
          setCities(res.cities.map((c) => c.city));
        }
      })
      .catch(() => {
        // Keep fallback cities
      });
  }, []);

  const loadPlanner = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<PlannerResponse>(
        `/api/v1/planner?city=${encodeURIComponent(selectedCity)}&activity=${encodeURIComponent(
          selectedActivity
        )}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load activity planner.");
    } finally {
      setLoading(false);
    }
  }, [selectedCity, selectedActivity]);

  useEffect(() => {
    loadPlanner();
  }, [loadPlanner]);

  const chartData =
    data?.hourly_outlook.map((w) => ({
      hourLabel: `${String(w.hour_ist).padStart(2, "0")}:00`,
      pm25: w.estimated_pm25,
      temp: w.feels_like_c ?? w.temperature_c,
      rain: w.rain_prob_pct ?? 0,
    })) || [];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              <Activity className="h-3.5 w-3.5" />
              Personal Exposure & Outdoor Timing
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              Activity & Exposure Planner
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Plan outdoor exercise, commuting, or fieldwork using upcoming weather forecasts, local
              hourly pollution cycles, and activity exertion sensitivity.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                City
              </span>
              <select
                value={selectedCity}
                onChange={(e) => setSelectedCity(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-700 focus:outline-none"
              >
                {cities.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Planned Activity
              </span>
              <select
                value={selectedActivity}
                onChange={(e) => setSelectedActivity(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-700 focus:outline-none"
              >
                {ACTIVITIES.map((act) => (
                  <option key={act.id} value={act.id}>
                    {act.label} ({act.note})
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
      </section>

      {loading ? (
        <LoadingPanel label={`Evaluating outdoor windows for ${selectedCity}...`} />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadPlanner} />
      ) : !data ? (
        <EmptyPanel
          title="No planner data available"
          description="Select another monitored city to review upcoming hourly exposure guidance."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">
                  Latest Observed Conditions
                </h2>
                {data.current_conditions && (
                  <AqiBadge
                    aqi={data.current_conditions.aqi_value}
                    category={data.current_conditions.aqi_category}
                    isEstimate={data.current_conditions.is_official_naqi === false}
                  />
                )}
              </div>

              {data.current_conditions ? (
                <div className="mt-4 space-y-3">
                  <div className="grid grid-cols-2 gap-3 text-sm">
                    <div className="rounded-xl bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Fine particles (PM2.5)</p>
                      <p className="mt-0.5 text-lg font-bold text-slate-900">
                        {data.current_conditions.pm25?.toFixed(1) ?? "—"} µg/m³
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Feels-like temperature</p>
                      <p className="mt-0.5 text-lg font-bold text-slate-900">
                        {(
                          data.current_conditions.apparent_temperature_c ??
                          data.current_conditions.temperature_c
                        )?.toFixed(1) ?? "—"}
                        °C
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Wind speed</p>
                      <p className="mt-0.5 text-base font-semibold text-slate-900">
                        {data.current_conditions.wind_speed_ms?.toFixed(1) ?? "—"} m/s
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">UV index</p>
                      <p className="mt-0.5 text-base font-semibold text-slate-900">
                        {data.current_conditions.uv_index?.toFixed(1) ?? "—"}
                      </p>
                    </div>
                  </div>
                  <p className="text-xs text-slate-500">
                    Observed timestamp: {formatUtcDate(data.current_conditions.ts_ist)} IST ·
                    Profile: <span className="font-medium text-slate-700">{data.exertion_profile}</span>
                  </p>
                </div>
              ) : (
                <p className="mt-4 text-xs text-slate-500">
                  Recent station observations are currently delayed for this city.
                </p>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    Best Daytime Windows (05:00 – 21:00 IST)
                  </h2>
                  <p className="text-xs text-slate-500">
                    Ranked by estimated fine-particle burden, rain chance, heat stress, and UV
                  </p>
                </div>
                <Clock className="h-4 w-4 text-teal-700" />
              </div>

              {data.best_daytime_windows.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">
                  Upcoming forecast windows are not yet populated. Run weather ingestion to refresh.
                </p>
              ) : (
                <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {data.best_daytime_windows.map((w) => (
                    <div
                      key={w.ts_ist}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-bold text-slate-900">
                          {formatUtcDate(w.ts_ist)} IST
                        </span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${suitabilityStyle(
                            w.suitability
                          )}`}
                        >
                          {w.suitability}
                        </span>
                      </div>

                      <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
                        <span className="inline-flex items-center gap-1">
                          <Wind className="h-3.5 w-3.5 text-sky-700" />
                          Est. PM2.5: <strong>{w.estimated_pm25}</strong> µg/m³
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Thermometer className="h-3.5 w-3.5 text-amber-700" />
                          {w.feels_like_c?.toFixed(1) ?? w.temperature_c?.toFixed(1) ?? "—"}°C
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <CloudRain className="h-3.5 w-3.5 text-sky-700" />
                          Rain {w.rain_prob_pct?.toFixed(0) ?? 0}%
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Sun className="h-3.5 w-3.5 text-amber-600" />
                          UV {w.uv_index?.toFixed(1) ?? "—"}
                        </span>
                      </div>

                      {w.concerns.length > 0 && (
                        <ul className="mt-2 space-y-0.5 text-[11px] text-slate-600">
                          {w.concerns.map((c) => (
                            <li key={c} className="flex items-center gap-1.5">
                              <AlertCircle className="h-3 w-3 shrink-0 text-amber-600" />
                              {c}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  24-Hour Expected Fine-Particle & Temperature Curve
                </h2>
                <p className="text-xs text-slate-500">
                  Blends 24h ML prediction, city hourly dispersion cycle, and Copernicus CAMS
                  forecasts
                </p>
              </div>
              <span className="text-xs font-medium text-sky-800">Forecast Estimate</span>
            </div>

            {chartData.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData}>
                    <defs>
                      <linearGradient id="plannerPmGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#0f766e" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#0f766e" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="hourLabel" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis
                      yAxisId="left"
                      tick={{ fontSize: 11, fill: "#475569" }}
                      label={{
                        value: "Est. PM2.5 (µg/m³)",
                        angle: -90,
                        position: "insideLeft",
                        style: { fontSize: 11, fill: "#475569" },
                      }}
                    />
                    <YAxis
                      yAxisId="right"
                      orientation="right"
                      tick={{ fontSize: 11, fill: "#0369a1" }}
                      label={{
                        value: "Feels Like (°C)",
                        angle: 90,
                        position: "insideRight",
                        style: { fontSize: 11, fill: "#0369a1" },
                      }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: "12px",
                        borderColor: "#cbd5e1",
                        fontSize: "12px",
                      }}
                    />
                    <Area
                      yAxisId="left"
                      type="monotone"
                      dataKey="pm25"
                      name="Est. PM2.5 (µg/m³)"
                      stroke="#0f766e"
                      strokeWidth={2}
                      fill="url(#plannerPmGrad)"
                    />
                    <Area
                      yAxisId="right"
                      type="monotone"
                      dataKey="temp"
                      name="Feels-like Temp (°C)"
                      stroke="#0369a1"
                      strokeWidth={1.75}
                      fill="transparent"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-sm text-slate-500">No hourly forecast points available.</p>
            )}
          </section>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-teal-700" />
                <h2 className="text-sm font-semibold text-slate-900">Practical Precautions</h2>
              </div>
              <ul className="mt-3 space-y-2 text-sm text-slate-700">
                {data.precautions.map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-700" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2">
                <Compass className="h-4 w-4 text-sky-700" />
                <h2 className="text-sm font-semibold text-slate-900">
                  Cleanest Monitored Indian Cities (30d Average)
                </h2>
              </div>
              <div className="mt-3 divide-y divide-slate-100">
                {data.cleaner_reference_cities.map((c) => (
                  <div key={c.city} className="flex items-center justify-between py-2 text-sm">
                    <span className="font-medium text-slate-800">{c.city}</span>
                    <div className="flex items-center gap-3">
                      <span className="text-xs text-slate-500">
                        {c.avg_pm25?.toFixed(1) ?? "—"} µg/m³
                      </span>
                      <AqiBadge category={c.dominant_aqi_category} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />
            <p>{data.disclaimer}</p>
          </div>
        </>
      )}
    </div>
  );
}
