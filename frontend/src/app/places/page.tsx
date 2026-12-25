"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Building2,
  CheckCircle2,
  Info,
  MapPin,
  MessageSquarePlus,
  Radio,
  School,
  ShieldAlert,
  Trees,
} from "lucide-react";

import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";

interface SensitiveLocation {
  location_key: string;
  name: string;
  category: string;
  city: string;
  lat: number;
  lon: number;
  notes: string | null;
  nearest_station: {
    location_id: number;
    station_name: string;
    agency: string | null;
    distance_km: number | null;
    latest_pm25: number | null;
    last_reading_utc: string | null;
    reliability_score: number | null;
    is_usable: boolean | null;
  } | null;
}

interface CommunityReport {
  report_id: string;
  city: string;
  area_name: string;
  category: string;
  description: string;
  lat: number | null;
  lon: number | null;
  observed_at: string;
  moderation_status: string;
  created_at: string;
}

const REPORT_CATEGORIES = [
  { id: "visible_smoke", label: "Visible Smoke Plume" },
  { id: "waste_burning", label: "Open Waste / Leaf Burning" },
  { id: "construction_dust", label: "Uncontrolled Construction Dust" },
  { id: "road_dust", label: "Heavy Roadside Dust" },
  { id: "industrial_odor", label: "Strong Industrial Odor / Haze" },
  { id: "other", label: "Other Visible Hazard" },
];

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

function placeIcon(category: string) {
  const c = category.toLowerCase();
  if (c.includes("school") || c.includes("university") || c.includes("campus")) {
    return <School className="h-4 w-4 text-sky-700" />;
  }
  if (c.includes("park") || c.includes("garden")) {
    return <Trees className="h-4 w-4 text-emerald-700" />;
  }
  return <Building2 className="h-4 w-4 text-teal-700" />;
}

export default function PlacesAndCommunityPage() {
  const [cityFilter, setCityFilter] = useState("");
  const [locations, setLocations] = useState<SensitiveLocation[]>([]);
  const [locDisclosure, setLocDisclosure] = useState("");
  const [reports, setReports] = useState<CommunityReport[]>([]);
  const [reportDisclaimer, setReportDisclaimer] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formCity, setFormCity] = useState("Delhi");
  const [areaName, setAreaName] = useState("");
  const [category, setCategory] = useState("visible_smoke");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitMessage, setSubmitMessage] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const query = cityFilter ? `?city=${encodeURIComponent(cityFilter)}` : "";
    try {
      const [locRes, repRes] = await Promise.all([
        apiFetch<{ locations: SensitiveLocation[]; disclosure: string }>(
          `/api/v1/locations${query}`
        ),
        apiFetch<{ reports: CommunityReport[]; disclaimer: string }>(
          `/api/v1/community${query}`
        ),
      ]);
      setLocations(locRes.locations || []);
      setLocDisclosure(locRes.disclosure || "");
      setReports(repRes.reports || []);
      setReportDisclaimer(repRes.disclaimer || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load places and community reports.");
    } finally {
      setLoading(false);
    }
  }, [cityFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setSubmitMessage(null);
    setSubmitError(null);
    try {
      const created = await apiFetch<CommunityReport>("/api/v1/community", {
        method: "POST",
        body: JSON.stringify({
          city: formCity,
          area_name: areaName,
          category,
          description,
        }),
      });
      setReports((prev) => [created, ...prev]);
      setAreaName("");
      setDescription("");
      setSubmitMessage(
        "Report submitted for moderation. It is marked as Pending Verification and separated from official measurements."
      );
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not submit observation.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-800">
              <Building2 className="h-3.5 w-3.5" />
              Public Institutions & Citizen Observations
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              Public Places & Community Reporting
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Check ambient background readings from the nearest reliable station around major
              hospitals, campuses, and parks, or log visible local smoke and dust incidents.
            </p>
          </div>

          <label className="block w-full md:w-56">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Filter by City
            </span>
            <select
              value={cityFilter}
              onChange={(e) => setCityFilter(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-teal-700 focus:outline-none"
            >
              <option value="">All Monitored Cities</option>
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
        </div>
      </section>

      {loading ? (
        <LoadingPanel label="Matching public places with nearest active monitoring stations..." />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadData} />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Sensitive Public Locations ({locations.length})
                </h2>
                <span className="text-xs font-medium text-slate-500">
                  Nearest usable government monitor
                </span>
              </div>

              {locDisclosure && (
                <div className="mt-3 flex items-start gap-2 rounded-xl border border-sky-200 bg-sky-50/70 p-3 text-xs text-sky-900">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
                  <span>{locDisclosure}</span>
                </div>
              )}

              {locations.length === 0 ? (
                <div className="mt-4">
                  <EmptyPanel
                    title="No listed public institutions for this filter"
                    description="Clear the city filter to browse monitored hospitals, schools, and parks across India."
                  />
                </div>
              ) : (
                <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
                  {locations.map((loc) => (
                    <div
                      key={loc.location_key}
                      className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-start gap-2.5">
                          <div className="mt-0.5 rounded-lg bg-white p-1.5 shadow-2xs">
                            {placeIcon(loc.category)}
                          </div>
                          <div>
                            <h3 className="text-sm font-semibold text-slate-900">{loc.name}</h3>
                            <p className="text-xs text-slate-500">
                              {loc.city} · <span className="capitalize">{loc.category}</span>
                            </p>
                          </div>
                        </div>
                      </div>

                      {loc.nearest_station ? (
                        <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3 text-xs">
                          <div className="flex items-center justify-between text-slate-500">
                            <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                              <Radio className="h-3.5 w-3.5 text-teal-700" />
                              {loc.nearest_station.station_name}
                            </span>
                            <span>{loc.nearest_station.distance_km ?? "—"} km away</span>
                          </div>
                          <div className="mt-2 flex items-center justify-between">
                            <div>
                              <span className="text-slate-500">Nearby PM2.5: </span>
                              <span className="font-bold text-slate-900">
                                {loc.nearest_station.latest_pm25?.toFixed(1) ?? "—"} µg/m³
                              </span>
                            </div>
                            <span
                              className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                loc.nearest_station.is_usable
                                  ? "bg-emerald-50 text-emerald-800"
                                  : "bg-amber-50 text-amber-800"
                              }`}
                            >
                              {loc.nearest_station.is_usable ? "Verified sensor" : "Low coverage"}
                            </span>
                          </div>
                          <p className="mt-1 text-[11px] text-slate-400">
                            Updated {formatUtcDate(loc.nearest_station.last_reading_utc)} ·{" "}
                            {loc.nearest_station.agency || "Public monitoring network"}
                          </p>
                        </div>
                      ) : (
                        <p className="mt-3 text-xs text-slate-500">
                          No active monitoring station matched nearby.
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Recent Community Observations ({reports.length})
                </h2>
                <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
                  Citizen Reports · Non-Scientific
                </span>
              </div>

              {reportDisclaimer && (
                <p className="mt-1.5 text-xs text-slate-500">{reportDisclaimer}</p>
              )}

              {reports.length === 0 ? (
                <div className="mt-4">
                  <EmptyPanel
                    title="No community reports submitted yet"
                    description="Use the form on the right to report visible smoke, waste burning, or construction dust in your neighbourhood."
                  />
                </div>
              ) : (
                <div className="mt-4 space-y-3">
                  {reports.map((rep) => (
                    <div
                      key={rep.report_id}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-xs font-semibold text-slate-900">
                          <MapPin className="h-3.5 w-3.5 text-teal-700" />
                          {rep.area_name}, {rep.city}
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700">
                            {rep.category.replace(/_/g, " ")}
                          </span>
                          <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                            {rep.moderation_status.replace(/_/g, " ")}
                          </span>
                        </div>
                      </div>
                      <p className="mt-2 text-sm text-slate-700">{rep.description}</p>
                      <p className="mt-1.5 text-[11px] text-slate-400">
                        Submitted {formatUtcDate(rep.created_at)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="space-y-4">
            <form
              onSubmit={handleSubmit}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-center gap-2">
                <MessageSquarePlus className="h-4 w-4 text-teal-700" />
                <h2 className="text-base font-semibold text-slate-900">
                  Report Local Environmental Incident
                </h2>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Help document visible dust or burning events near your neighbourhood. Reports enter
                a moderation queue and never overwrite sensor data.
              </p>

              <div className="mt-4 space-y-3">
                <label className="block">
                  <span className="text-xs font-semibold text-slate-700">City</span>
                  <select
                    value={formCity}
                    onChange={(e) => setFormCity(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-700 focus:outline-none"
                  >
                    {CITIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="text-xs font-semibold text-slate-700">
                    Neighbourhood / Landmark
                  </span>
                  <input
                    type="text"
                    required
                    minLength={2}
                    maxLength={120}
                    placeholder="e.g. Anand Vihar Bus Terminal"
                    value={areaName}
                    onChange={(e) => setAreaName(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-700 focus:outline-none"
                  />
                </label>

                <label className="block">
                  <span className="text-xs font-semibold text-slate-700">Incident Type</span>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-700 focus:outline-none"
                  >
                    {REPORT_CATEGORIES.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="text-xs font-semibold text-slate-700">
                    What did you observe?
                  </span>
                  <textarea
                    required
                    minLength={10}
                    maxLength={500}
                    rows={4}
                    placeholder="Describe visible smoke, dust plumes, duration, and approximate direction..."
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-700 focus:outline-none"
                  />
                </label>

                {submitMessage && (
                  <div className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
                    <span>{submitMessage}</span>
                  </div>
                )}

                {submitError && (
                  <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
                    <span>{submitError}</span>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
                >
                  {submitting ? "Submitting Observation..." : "Submit Community Report"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
