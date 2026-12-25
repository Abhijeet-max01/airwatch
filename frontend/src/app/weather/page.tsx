"use client";

import { useCallback, useEffect, useState } from "react";
import {
  CloudRain,
  CloudSun,
  Compass,
  Droplets,
  Eye,
  Gauge,
  Sun,
  Thermometer,
  Wind,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { AqiBadge } from "@/components/AqiBadge";
import { ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface WeatherNationalResponse {
  summary: {
    cities_count: number;
    avg_temp_c: number | null;
    avg_wind_ms: number | null;
    low_wind_cities: string[];
    rain_cities: string[];
    narrative: string;
  };
  cities: Array<{
    city: string;
    state: string;
    temperature_c: number | null;
    apparent_temperature_c: number | null;
    humidity_pct: number | null;
    wind_speed_ms: number | null;
    wind_cardinal: string;
    precipitation_mm: number | null;
    weather_label: string;
    pm25: number | null;
    aqi_category: string | null;
  }>;
}

interface CityWeatherResponse {
  city: { city: string; state: string; region: string };
  current: {
    ts_ist: string;
    temperature_c: number | null;
    apparent_temperature_c: number | null;
    humidity_pct: number | null;
    precipitation_prob_pct: number | null;
    precipitation_mm: number | null;
    wind_speed_ms: number | null;
    wind_cardinal: string;
    pressure_msl_hpa: number | null;
    cloud_cover_pct: number | null;
    visibility_km: number | null;
    boundary_layer_height_m: number | null;
    uv_index: number | null;
    weather_label: string;
    pm25: number | null;
    aqi_value: number | null;
    aqi_category: string | null;
  } | null;
  hourly_forecast: Array<{
    ts_ist: string;
    temperature_c: number | null;
    apparent_temperature_c: number | null;
    precipitation_prob_pct: number | null;
    wind_speed_ms: number | null;
    boundary_layer_height_m: number | null;
    cams_pm25: number | null;
  }>;
  daily_forecast: Array<{
    forecast_date: string;
    temp_min_c: number | null;
    temp_max_c: number | null;
    feels_like_max_c: number | null;
    avg_humidity_pct: number | null;
    max_rain_prob_pct: number | null;
    total_precip_mm: number | null;
    avg_wind_ms: number | null;
    avg_pblh_m: number | null;
    max_uv_index: number | null;
  }>;
  correlations: {
    wind_vs_pm25: number | null;
    mixing_height_vs_pm25: number | null;
    humidity_vs_pm25: number | null;
    sample_hours: number;
  };
  plain_language_insights: string[];
}

export default function WeatherIntelligencePage() {
  const [national, setNational] = useState<WeatherNationalResponse | null>(null);
  const [selectedCity, setSelectedCity] = useState("Delhi");
  const [cityWeather, setCityWeather] = useState<CityWeatherResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async (city: string) => {
    setLoading(true);
    setError(null);
    try {
      const [nat, cw] = await Promise.all([
        apiFetch<WeatherNationalResponse>("/api/v1/weather"),
        apiFetch<CityWeatherResponse>(`/api/v1/weather/${encodeURIComponent(city)}`),
      ]);
      setNational(nat);
      setCityWeather(cw);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load weather intelligence");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll(selectedCity);
  }, [selectedCity, loadAll]);

  if (loading && !cityWeather) return <LoadingPanel label="Loading meteorological telemetry & 7-day forecasts..." />;
  if (error) return <ErrorPanel message={error} onRetry={() => loadAll(selectedCity)} />;
  if (!national || !cityWeather) return null;

  const cur = cityWeather.current;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-2xl">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Weather &amp; Atmospheric Dispersion Intelligence
          </h1>
          <p className="mt-1 text-sm text-slate-600">{national.summary.narrative}</p>
        </div>

        <div className="w-full sm:w-56">
          <label className="mb-1 block text-xs font-semibold text-slate-500">
            Select City
          </label>
          <select
            value={selectedCity}
            onChange={(e) => setSelectedCity(e.target.value)}
            className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-600 focus:outline-none"
          >
            {national.cities.map((c) => (
              <option key={c.city} value={c.city}>
                {c.city} ({c.temperature_c ?? "—"}°C)
              </option>
            ))}
          </select>
        </div>
      </header>

      {/* Current Weather Conditions */}
      {cur && (
        <section className="grid gap-4 lg:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-[#0f172a] p-6 text-white shadow-xs">
            <div className="flex items-start justify-between">
              <div>
                <div className="text-xs font-medium text-teal-300">Current Conditions</div>
                <h2 className="mt-1 text-2xl font-bold">{cityWeather.city.city}</h2>
                <div className="text-xs text-slate-400">{cur.weather_label}</div>
              </div>
              <CloudSun className="h-8 w-8 text-teal-300" />
            </div>

            <div className="mt-5 flex items-baseline gap-3">
              <span className="text-4xl font-bold">{cur.temperature_c ?? "—"}°C</span>
              <span className="text-sm text-slate-300">
                Feels like {cur.apparent_temperature_c ?? "—"}°C
              </span>
            </div>

            {cur.pm25 !== null && (
              <div className="mt-5 flex items-center justify-between border-t border-slate-800 pt-4 text-xs">
                <span className="text-slate-300">Paired Air Quality: {cur.pm25} µg/m³ PM2.5</span>
                <AqiBadge category={cur.aqi_category} aqi={cur.aqi_value} />
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:grid-cols-4 lg:col-span-2">
            <div className="rounded-xl bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 text-xs text-slate-500">
                <Wind className="h-3.5 w-3.5 text-teal-700" /> Wind
              </div>
              <div className="mt-1 text-lg font-bold text-slate-900">
                {cur.wind_speed_ms ?? "—"} m/s
              </div>
              <div className="text-[11px] text-slate-500">Direction: {cur.wind_cardinal}</div>
            </div>

            <div className="rounded-xl bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 text-xs text-slate-500">
                <Droplets className="h-3.5 w-3.5 text-sky-700" /> Humidity
              </div>
              <div className="mt-1 text-lg font-bold text-slate-900">
                {cur.humidity_pct ?? "—"}%
              </div>
              <div className="text-[11px] text-slate-500">Cloud cover: {cur.cloud_cover_pct ?? "—"}%</div>
            </div>

            <div className="rounded-xl bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 text-xs text-slate-500">
                <CloudRain className="h-3.5 w-3.5 text-indigo-600" /> Rainfall
              </div>
              <div className="mt-1 text-lg font-bold text-slate-900">
                {cur.precipitation_mm ?? 0} mm
              </div>
              <div className="text-[11px] text-slate-500">
                Rain chance: {cur.precipitation_prob_pct ?? 0}%
              </div>
            </div>

            <div className="rounded-xl bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 text-xs text-slate-500">
                <Eye className="h-3.5 w-3.5 text-slate-700" /> Visibility
              </div>
              <div className="mt-1 text-lg font-bold text-slate-900">
                {cur.visibility_km ?? "—"} km
              </div>
              <div className="text-[11px] text-slate-500">Pressure: {cur.pressure_msl_hpa ?? "—"} hPa</div>
            </div>

            <div className="rounded-xl bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 text-xs text-slate-500">
                <Sun className="h-3.5 w-3.5 text-amber-600" /> UV Index
              </div>
              <div className="mt-1 text-lg font-bold text-slate-900">{cur.uv_index ?? "—"}</div>
              <div className="text-[11px] text-slate-500">Solar exposure</div>
            </div>

            <div className="col-span-2 rounded-xl border border-teal-200 bg-teal-50/60 p-3 sm:col-span-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-teal-900">
                <Gauge className="h-3.5 w-3.5" /> Atmospheric Mixing Height: {cur.boundary_layer_height_m ?? "—"} m
              </div>
              <p className="mt-1 text-xs text-teal-800">
                {cityWeather.plain_language_insights[0]}
              </p>
            </div>
          </div>
        </section>
      )}

      {/* 7-Day Daily Weather Outlook */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="mb-1 text-base font-bold text-slate-900">7-Day Weather &amp; Dispersion Outlook</h2>
        <p className="mb-4 text-xs text-slate-500">
          Forecasted temperature range, rainfall chance, winds, and atmospheric mixing height (Open-Meteo)
        </p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-7">
          {cityWeather.daily_forecast.map((d) => (
            <div key={d.forecast_date} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs">
              <div className="font-bold text-slate-900">{d.forecast_date}</div>
              <div className="mt-1.5 flex items-center gap-1 font-semibold text-slate-800">
                <Thermometer className="h-3.5 w-3.5 text-sky-700" />
                {d.temp_min_c}° – {d.temp_max_c}°C
              </div>
              <div className="mt-1 text-slate-600">Wind: {d.avg_wind_ms} m/s</div>
              <div className="text-slate-600">
                Rain: {d.max_rain_prob_pct ?? 0}% ({d.total_precip_mm ?? 0} mm)
              </div>
              <div className="mt-1 text-[11px] text-teal-800">
                Mix layer: {d.avg_pblh_m ?? "—"} m
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Hourly Weather + CAMS Timeline & Weather-Pollution Relationship */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="mb-1 text-base font-bold text-slate-900">
            Upcoming Hourly Temperature, Wind &amp; Rain Probability
          </h2>
          <p className="mb-4 text-xs text-slate-500">Next 48–72 hours meteorological forecast</p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={cityWeather.hourly_forecast.slice(0, 48)}>
                <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                <XAxis
                  dataKey="ts_ist"
                  tickFormatter={(v) => String(v).slice(11, 16)}
                  stroke="#64748b"
                  tick={{ fontSize: 11 }}
                />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area
                  type="monotone"
                  dataKey="temperature_c"
                  name="Temp (°C)"
                  stroke="#0369a1"
                  fill="#0369a1"
                  fillOpacity={0.14}
                />
                <Area
                  type="monotone"
                  dataKey="wind_speed_ms"
                  name="Wind (m/s)"
                  stroke="#0f766e"
                  fill="#0f766e"
                  fillOpacity={0.12}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="mb-1 text-base font-bold text-slate-900">
            How Weather Relates to Air Quality in {cityWeather.city.city}
          </h2>
          <p className="mb-4 text-xs text-slate-500">
            Statistical correlations computed across {cityWeather.correlations.sample_hours.toLocaleString()} observed hours
          </p>

          <div className="grid grid-cols-3 gap-3 text-center text-xs">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-slate-500">Wind vs PM2.5</div>
              <div className="mt-1 text-xl font-bold text-slate-900">
                {cityWeather.correlations.wind_vs_pm25 ?? "—"}
              </div>
              <div className="text-[11px] text-slate-500">Negative = wind clears air</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-slate-500">Mixing Height vs PM2.5</div>
              <div className="mt-1 text-xl font-bold text-slate-900">
                {cityWeather.correlations.mixing_height_vs_pm25 ?? "—"}
              </div>
              <div className="text-[11px] text-slate-500">Negative = deeper air dilutes</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-slate-500">Humidity vs PM2.5</div>
              <div className="mt-1 text-xl font-bold text-slate-900">
                {cityWeather.correlations.humidity_vs_pm25 ?? "—"}
              </div>
              <div className="text-[11px] text-slate-500">Observed moisture link</div>
            </div>
          </div>

          <div className="mt-4 space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
              <Compass className="h-4 w-4 text-teal-700" /> Plain-Language Takeaways
            </div>
            {cityWeather.plain_language_insights.map((ins, i) => (
              <p key={i} className="text-xs leading-relaxed text-slate-600">
                • {ins}
              </p>
            ))}
          </div>

          <div className="mt-4 h-36 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cityWeather.daily_forecast}>
                <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
                <XAxis dataKey="forecast_date" stroke="#64748b" tick={{ fontSize: 10 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="max_rain_prob_pct" name="Max Rain Prob (%)" fill="#0369a1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>
    </div>
  );
}
