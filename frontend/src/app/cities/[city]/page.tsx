"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  Clock,
  CloudSun,
  FlaskConical,
  Info,
  Radio,
  Satellite,
  Wind,
} from "lucide-react";
import {
  Bar,
  BarChart,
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

interface CityDetailResponse {
  city: {
    city: string;
    state: string;
    region: string;
    population_millions: number | null;
    elevation_m: number | null;
    regime_label: string | null;
    regime_summary: string | null;
  };
  daily: {
    reading_date: string;
    avg_pm25: number | null;
    avg_pm10: number | null;
    avg_no2: number | null;
    avg_o3: number | null;
    avg_temp_c: number | null;
    avg_feels_like_c: number | null;
    avg_humidity_pct: number | null;
    avg_wind_speed_ms: number | null;
    avg_pblh_m: number | null;
    total_precip_mm: number | null;
    aqi_value: number | null;
    aqi_category: string | null;
    is_official_naqi: boolean | null;
  }[];
  recent_hourly: {
    ts_ist: string;
    pm25: number | null;
    pm10: number | null;
    no2: number | null;
    o3: number | null;
    aqi_value: number | null;
    aqi_category: string | null;
    is_official_naqi: boolean | null;
    aqi_basis: string | null;
    temperature_c: number | null;
    apparent_temperature_c: number | null;
    humidity_pct: number | null;
    wind_speed_ms: number | null;
    precipitation_mm: number | null;
    boundary_layer_height_m: number | null;
    uv_index: number | null;
    cams_pm25: number | null;
  }[];
  diurnal_profile: {
    hour_of_day: number;
    avg_pm25: number | null;
    avg_wind_speed_ms: number | null;
    avg_pblh_m: number | null;
  }[];
  weather_regimes: {
    dispersion_regime: string;
    hours: number;
    avg_pm25: number | null;
    avg_wind_ms: number | null;
    avg_pblh_m: number | null;
  }[];
  satellite_vs_ground: {
    reading_date: string;
    ground_pm25: number | null;
    satellite_cams_pm25: number | null;
    abs_error_pm25: number | null;
  }[];
  stations: {
    location_id: number;
    station_name: string;
    agency: string | null;
    readings: number;
    coverage: number | null;
    reliability_score: number | null;
    is_usable: boolean;
    quality_note: string | null;
    last_reading: string | null;
  }[];
  forecasts: {
    horizon_hours: number;
    target_ts_utc: string;
    model_name: string;
    predicted_pm25: number;
    lower_ci_pm25: number;
    upper_ci_pm25: number;
    predicted_aqi: number | null;
    predicted_category: string | null;
    risk_level: string | null;
  }[];
}

const POLLUTANTS = [
  { key: "avg_pm25", label: "Fine Particles (PM2.5 µg/m³)" },
  { key: "avg_pm10", label: "Coarse Particles (PM10 µg/m³)" },
  { key: "avg_no2", label: "Nitrogen Dioxide (NO₂ µg/m³)" },
  { key: "avg_o3", label: "Ozone (O₃ µg/m³)" },
] as const;

export default function CityDetailPage() {
  const params = useParams<{ city: string }>();
  const cityParam = decodeURIComponent(params.city || "Delhi");

  const [days, setDays] = useState(30);
  const [pollutant, setPollutant] = useState<(typeof POLLUTANTS)[number]["key"]>("avg_pm25");
  const [showTech, setShowTech] = useState(false);
  const [data, setData] = useState<CityDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCity = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<CityDetailResponse>(
        `/api/v1/cities/${encodeURIComponent(cityParam)}?days=${days}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load city analytics.");
    } finally {
      setLoading(false);
    }
  }, [cityParam, days]);

  useEffect(() => {
    loadCity();
  }, [loadCity]);

  const latestHour =
    data?.recent_hourly && data.recent_hourly.length > 0
      ? data.recent_hourly[data.recent_hourly.length - 1]
      : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/cities"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Monitored Cities
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          {[7, 14, 30, 60].map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                days === d
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {d} Days
            </button>
          ))}
          <button
            onClick={() => setShowTech((v) => !v)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            {showTech ? "Hide Technical Details" : "Show Technical Details"}
          </button>
        </div>
      </div>

      {loading ? (
        <LoadingPanel label={`Loading ${cityParam} air quality, weather, and station records...`} />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadCity} />
      ) : !data ? (
        <EmptyPanel
          title={`No data found for ${cityParam}`}
          description="Verify city name or return to the monitored cities directory."
        />
      ) : (
        <>
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <div className="flex flex-wrap items-center gap-3">
                  <h1 className="text-2xl font-bold tracking-tight text-slate-900">
                    {data.city.city}
                  </h1>
                  {latestHour && (
                    <AqiBadge
                      aqi={latestHour.aqi_value}
                      category={latestHour.aqi_category}
                      isEstimate={latestHour.is_official_naqi === false}
                    />
                  )}
                  {data.city.regime_label && (
                    <span className="rounded-full border border-teal-200 bg-teal-50 px-3 py-0.5 text-xs font-semibold text-teal-800">
                      {data.city.regime_label}
                    </span>
                  )}
                </div>
                <p className="mt-1 text-sm text-slate-600">
                  {data.city.state} · {data.city.region}
                  {data.city.population_millions
                    ? ` · Pop. ~${data.city.population_millions.toFixed(1)}M`
                    : ""}
                </p>
                {data.city.regime_summary && (
                  <p className="mt-2 max-w-3xl text-sm text-slate-700">{data.city.regime_summary}</p>
                )}
              </div>

              <div className="flex flex-wrap gap-2">
                <Link
                  href={`/weather?city=${encodeURIComponent(data.city.city)}`}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-sky-200 bg-sky-50 px-3.5 py-2 text-xs font-semibold text-sky-900 hover:bg-sky-100"
                >
                  <CloudSun className="h-3.5 w-3.5" />
                  Weather Intelligence
                </Link>
                <Link
                  href={`/investigate?city=${encodeURIComponent(data.city.city)}`}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <FlaskConical className="h-3.5 w-3.5" />
                  Investigate Spikes
                </Link>
              </div>
            </div>

            {latestHour && (
              <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Fine Particles (PM2.5)</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-900">
                    {latestHour.pm25?.toFixed(1) ?? "—"} µg/m³
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Coarse Particles (PM10)</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-900">
                    {latestHour.pm10?.toFixed(1) ?? "—"} µg/m³
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Temperature (Feels)</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-900">
                    {latestHour.temperature_c?.toFixed(1) ?? "—"}° (
                    {latestHour.apparent_temperature_c?.toFixed(1) ?? "—"}°)
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Humidity</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-900">
                    {latestHour.humidity_pct?.toFixed(0) ?? "—"}%
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Wind Speed</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-900">
                    {latestHour.wind_speed_ms?.toFixed(1) ?? "—"} m/s
                  </p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Mixing Height</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-900">
                    {latestHour.boundary_layer_height_m?.toFixed(0) ?? "—"} m
                  </p>
                </div>
              </div>
            )}

            {latestHour && showTech && (
              <div className="mt-3 flex items-center gap-2 text-xs text-slate-500">
                <Info className="h-3.5 w-3.5" />
                Latest timestamp: {formatUtcDate(latestHour.ts_ist)} IST · AQI basis:{" "}
                {latestHour.aqi_basis || (latestHour.is_official_naqi ? "CPCB NAQI" : "Sub-index")}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Daily Pollution vs. Wind Speed ({days} Days)
                </h2>
                <p className="text-xs text-slate-500">
                  Compare pollutant concentration against daily wind speed to inspect dispersion
                </p>
              </div>
              <select
                value={pollutant}
                onChange={(e) => setPollutant(e.target.value as (typeof POLLUTANTS)[number]["key"])}
                className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 focus:border-teal-700 focus:outline-none"
              >
                {POLLUTANTS.map((p) => (
                  <option key={p.key} value={p.key}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>

            {data.daily.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.daily}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="reading_date" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis
                      yAxisId="right"
                      orientation="right"
                      tick={{ fontSize: 11, fill: "#0369a1" }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: "12px",
                        borderColor: "#cbd5e1",
                        fontSize: "12px",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      yAxisId="left"
                      type="monotone"
                      dataKey={pollutant}
                      name={POLLUTANTS.find((p) => p.key === pollutant)?.label || pollutant}
                      stroke="#0f172a"
                      strokeWidth={2.2}
                      dot={false}
                    />
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="avg_wind_speed_ms"
                      name="Wind Speed (m/s)"
                      stroke="#0369a1"
                      strokeWidth={1.8}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-sm text-slate-500">No daily records available in this window.</p>
            )}
          </section>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-4 flex items-center gap-2">
                <Clock className="h-4 w-4 text-teal-700" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    Typical Time-of-Day Cycle (IST)
                  </h2>
                  <p className="text-xs text-slate-500">
                    Average PM2.5 by hour of day showing morning/evening accumulation vs afternoon
                    mixing
                  </p>
                </div>
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.diurnal_profile}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="hour_of_day" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip />
                    <Bar
                      dataKey="avg_pm25"
                      name="Avg PM2.5 (µg/m³)"
                      fill="#0f766e"
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-4 flex items-center gap-2">
                <Satellite className="h-4 w-4 text-sky-700" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    Satellite (CAMS) vs. Ground Sensors
                  </h2>
                  <p className="text-xs text-slate-500">
                    Cross-checking Copernicus atmospheric estimates against city ground stations
                  </p>
                </div>
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.satellite_vs_ground}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="reading_date" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="ground_pm25"
                      name="Ground Monitors (µg/m³)"
                      stroke="#0f172a"
                      strokeWidth={2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="satellite_cams_pm25"
                      name="Satellite CAMS (µg/m³)"
                      stroke="#0369a1"
                      strokeWidth={2}
                      strokeDasharray="4 4"
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Wind className="h-4 w-4 text-teal-700" />
                <h2 className="text-base font-semibold text-slate-900">
                  Weather Dispersion Conditions
                </h2>
              </div>
              <div className="space-y-2.5">
                {data.weather_regimes.map((wr) => (
                  <div
                    key={wr.dispersion_regime}
                    className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-2.5 text-sm"
                  >
                    <div>
                      <p className="font-semibold text-slate-900">{wr.dispersion_regime}</p>
                      <p className="text-xs text-slate-500">
                        {wr.hours} hours observed · Avg wind {wr.avg_wind_ms ?? "—"} m/s
                        {showTech ? ` · Mixing layer ${wr.avg_pblh_m ?? "—"} m` : ""}
                      </p>
                    </div>
                    <span className="text-sm font-bold text-slate-900">
                      {wr.avg_pm25 ?? "—"} µg/m³
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="mb-3 text-base font-semibold text-slate-900">
                Multi-Horizon ML Forecasts (With 80% Range)
              </h2>
              {data.forecasts.length === 0 ? (
                <p className="text-sm text-slate-500">No active forecasts published yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.forecasts.map((fc) => (
                    <div
                      key={fc.horizon_hours}
                      className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-2.5 text-sm"
                    >
                      <div>
                        <p className="font-semibold text-slate-900">
                          +{fc.horizon_hours}h Forecast ·{" "}
                          <span className="text-teal-800">{fc.predicted_pm25.toFixed(1)} µg/m³</span>
                        </p>
                        <p className="text-xs text-slate-500">
                          Expected range: {fc.lower_ci_pm25.toFixed(0)}–{fc.upper_ci_pm25.toFixed(0)}{" "}
                          µg/m³ · Risk: {fc.risk_level || "Normal"}
                        </p>
                      </div>
                      <AqiBadge category={fc.predicted_category} aqi={fc.predicted_aqi} />
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center gap-2">
              <Radio className="h-4 w-4 text-teal-700" />
              <h2 className="text-base font-semibold text-slate-900">
                Ground Monitoring Stations ({data.stations.length})
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <th className="pb-2 pr-4">Station</th>
                    <th className="pb-2 pr-4">Network</th>
                    <th className="pb-2 pr-4">Status</th>
                    <th className="pb-2 pr-4">Coverage</th>
                    {showTech && <th className="pb-2 pr-4">Reliability</th>}
                    <th className="pb-2">Last Update</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.stations.map((st) => (
                    <tr key={st.location_id}>
                      <td className="py-2.5 pr-4 font-medium text-slate-900">{st.station_name}</td>
                      <td className="py-2.5 pr-4 text-xs text-slate-600">{st.agency || "Public"}</td>
                      <td className="py-2.5 pr-4">
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                            st.is_usable
                              ? "bg-emerald-50 text-emerald-800"
                              : "bg-amber-50 text-amber-800"
                          }`}
                        >
                          {st.is_usable ? "Operational" : st.quality_note || "Needs check"}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 text-xs text-slate-600">
                        {st.coverage !== null && st.coverage !== undefined
                          ? `${(st.coverage * 100).toFixed(0)}%`
                          : "—"}
                      </td>
                      {showTech && (
                        <td className="py-2.5 pr-4 text-xs font-semibold text-slate-800">
                          {st.reliability_score?.toFixed(1) ?? "—"}%
                        </td>
                      )}
                      <td className="py-2.5 text-xs text-slate-500">
                        {formatUtcDate(st.last_reading)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
