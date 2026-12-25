"use client";

import { useCallback, useEffect, useState } from "react";
import { Download, FileText, Printer, RefreshCw } from "lucide-react";

import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";

interface BriefingReport {
  report_id: string;
  report_type: string;
  city: string | null;
  title: string;
  summary_markdown: string;
  metrics_snapshot: Record<string, unknown>;
  provider: string;
  created_at: string;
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

function cleanLine(line: string): string {
  return line
    .replace(/^#{1,6}\s+/, "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .trim();
}

export default function BriefingsPage() {
  const [reports, setReports] = useState<BriefingReport[]>([]);
  const [selected, setSelected] = useState<BriefingReport | null>(null);
  const [period, setPeriod] = useState<"daily" | "weekly">("daily");
  const [city, setCity] = useState("");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ reports: BriefingReport[] }>("/api/v1/ai/reports");
      const list = res.reports || [];
      setReports(list);
      if (list.length > 0) {
        setSelected((prev) => prev || list[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load briefings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  async function handleGenerate() {
    setGenerating(true);
    setError(null);
    try {
      const created = await apiFetch<BriefingReport>("/api/v1/ai/reports/generate", {
        method: "POST",
        body: JSON.stringify({
          city: city || null,
          period,
        }),
      });
      setReports((prev) => [created, ...prev]);
      setSelected(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate briefing.");
    } finally {
      setGenerating(false);
    }
  }

  function handleDownloadJson() {
    if (!selected) return;
    const blob = new Blob([JSON.stringify(selected, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `airwatch-${selected.report_type}-${selected.city || "india"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs print:hidden">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              <FileText className="h-3.5 w-3.5" />
              Automated Environmental Reporting
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              Daily & Weekly Environmental Briefings
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Generate grounded India-wide or city-specific environmental summaries covering air
              quality trends, weather drivers, forecasts, hazards, and station health.
            </p>
          </div>

          <div className="flex flex-wrap items-end gap-2.5">
            <label className="block">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Horizon
              </span>
              <select
                value={period}
                onChange={(e) => setPeriod(e.target.value as "daily" | "weekly")}
                className="mt-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-900"
              >
                <option value="daily">Daily Briefing</option>
                <option value="weekly">Weekly Summary (7d)</option>
              </select>
            </label>

            <label className="block">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Scope
              </span>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="mt-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-900"
              >
                <option value="">All India Overview</option>
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <button
              onClick={handleGenerate}
              disabled={generating}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${generating ? "animate-spin" : ""}`} />
              {generating ? "Generating..." : "Generate Briefing"}
            </button>
          </div>
        </div>
      </section>

      {loading ? (
        <LoadingPanel label="Loading archived environmental briefings..." />
      ) : error ? (
        <ErrorPanel message={error} onRetry={loadReports} />
      ) : reports.length === 0 ? (
        <EmptyPanel
          title="No briefings generated yet"
          description="Click Generate Briefing above to produce your first daily or weekly environmental summary."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <aside className="space-y-2.5 print:hidden">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Recent Briefings ({reports.length})
            </h2>
            <div className="max-h-[600px] space-y-2 overflow-y-auto pr-1">
              {reports.map((r) => (
                <button
                  key={r.report_id}
                  onClick={() => setSelected(r)}
                  className={`w-full rounded-xl border p-3.5 text-left transition ${
                    selected?.report_id === r.report_id
                      ? "border-teal-700 bg-teal-50/70"
                      : "border-slate-200 bg-white hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-[11px] font-semibold uppercase text-slate-500">
                    <span>{r.report_type.replace(/_/g, " ")}</span>
                    <span>{formatUtcDate(r.created_at)}</span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-slate-900">{r.title}</p>
                </button>
              ))}
            </div>
          </aside>

          <article className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-2">
            {selected ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                  <div>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-slate-700">
                      {selected.report_type.replace(/_/g, " ")}
                      {selected.city ? ` · ${selected.city}` : " · National"}
                    </span>
                    <h2 className="mt-2 text-xl font-bold text-slate-900">{selected.title}</h2>
                    <p className="mt-1 text-xs text-slate-500">
                      Generated {formatUtcDate(selected.created_at)} · Grounded via{" "}
                      {selected.provider.replace(/_/g, " ")}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 print:hidden">
                    <button
                      onClick={() => window.print()}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <Printer className="h-3.5 w-3.5" />
                      Print / PDF
                    </button>
                    <button
                      onClick={handleDownloadJson}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <Download className="h-3.5 w-3.5" />
                      JSON
                    </button>
                  </div>
                </div>

                <div className="space-y-2.5 text-sm leading-relaxed text-slate-700">
                  {selected.summary_markdown.split("\n").map((rawLine, idx) => {
                    const line = cleanLine(rawLine);
                    if (!line) return <div key={idx} className="h-1" />;
                    const isHeading = /^\d+\./.test(line) || rawLine.trim().startsWith("#");
                    if (isHeading) {
                      return (
                        <h3 key={idx} className="pt-2 text-base font-bold text-slate-900">
                          {line}
                        </h3>
                      );
                    }
                    return (
                      <p key={idx} className="text-slate-700">
                        {line}
                      </p>
                    );
                  })}
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500">Select a briefing from the archive.</p>
            )}
          </article>
        </div>
      )}
    </div>
  );
}
