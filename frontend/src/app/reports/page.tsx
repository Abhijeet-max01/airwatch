"use client";

import { useCallback, useEffect, useState } from "react";
import { FileText, PlusCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatUtcDate } from "@/lib/aqi";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/StateViews";

interface AIReport {
  report_id: string;
  report_type: string;
  city: string | null;
  title: string;
  summary_markdown: string;
  provider: string;
  created_at: string;
}

export default function ReportsPage() {
  const [reports, setReports] = useState<AIReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ reports: AIReport[] }>("/api/v1/ai/reports");
      setReports(res.reports);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI reports");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function generateNew() {
    setGenerating(true);
    setError(null);
    try {
      const report = await apiFetch<AIReport>("/api/v1/ai/reports/generate", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setReports((prev) => [report, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate briefing");
    } finally {
      setGenerating(false);
    }
  }

  if (loading) return <LoadingPanel label="Loading AI environmental intelligence briefings..." />;
  if (error) return <ErrorPanel message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            AI Environmental Briefings
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Automated daily &amp; operational summaries grounded strictly in Gold marts, ML forecasts, and DQ checks.
          </p>
        </div>

        <button
          onClick={generateNew}
          disabled={generating}
          className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
        >
          <PlusCircle className="h-4 w-4" />
          {generating ? "Generating Briefing..." : "Generate Live Briefing"}
        </button>
      </header>

      {reports.length === 0 ? (
        <EmptyPanel
          title="No briefings generated yet"
          description="Click 'Generate Live Briefing' above to create a data-grounded report stored in app.ai_reports."
        />
      ) : (
        <div className="space-y-4">
          {reports.map((r) => (
            <article
              key={r.report_id}
              className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-6 space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2d44] pb-3">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-emerald-400" />
                  <h2 className="text-base font-bold text-white">{r.title}</h2>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-400">
                  <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                    {r.provider}
                  </span>
                  <span>{formatUtcDate(r.created_at)}</span>
                </div>
              </div>
              <div className="whitespace-pre-line text-sm leading-relaxed text-slate-200">
                {r.summary_markdown}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
