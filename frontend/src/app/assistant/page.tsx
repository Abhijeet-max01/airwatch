"use client";

import { useState } from "react";
import { Bot, Code2, Send, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface AssistantResponse {
  question: string;
  answer: string;
  provider: string;
  detected_city: string | null;
  citations: string[];
  sources_used: string[];
}

interface NL2SQLResponse {
  question: string;
  provider: string;
  sql: string;
  row_count: number;
  rows: Array<Record<string, unknown>>;
  error: string | null;
}

const SAMPLE_QUESTIONS = [
  "Which cities have the worst air quality over the last 30 days?",
  "Why has pollution increased in Delhi and what do weather patterns show?",
  "What sensor anomalies were detected recently?",
  "How does Mumbai's air quality compare with Bengaluru?",
];

const SAMPLE_SQL_PROMPTS = [
  "Show top 10 cities ranked by 30-day average PM2.5 and NAAQS exceedances",
  "List stations flagged as frozen or unreliable",
  "Compare average PM2.5 across wind and boundary layer dispersion regimes",
  "Show 24-hour ML forecasts across all cities",
];

export default function AssistantPage() {
  const [mode, setMode] = useState<"chat" | "nl2sql">("chat");
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [chatHistory, setChatHistory] = useState<AssistantResponse[]>([]);
  const [sqlResult, setSqlResult] = useState<NL2SQLResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleAsk(qText?: string) {
    const query = (qText ?? question).trim();
    if (query.length < 3) return;
    setLoading(true);
    setError(null);
    try {
      if (mode === "chat") {
        const res = await apiFetch<AssistantResponse>("/api/v1/ai/ask", {
          method: "POST",
          body: JSON.stringify({ question: query }),
        });
        setChatHistory((prev) => [res, ...prev]);
      } else {
        const res = await apiFetch<NL2SQLResponse>("/api/v1/ai/nl2sql", {
          method: "POST",
          body: JSON.stringify({ question: query }),
        });
        setSqlResult(res);
      }
      if (!qText) setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI service error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Grounded AI Assistant &amp; NL-to-SQL Explorer
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Ask environmental questions backed by live Gold/ML database queries, CPCB/WHO RAG docs, and AST-validated read-only SQL.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setMode("chat")}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
              mode === "chat"
                ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                : "border-[#1e2d44] bg-[#0d1522] text-slate-400"
            }`}
          >
            <Bot className="h-3.5 w-3.5" /> AI Analyst
          </button>
          <button
            onClick={() => setMode("nl2sql")}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
              mode === "nl2sql"
                ? "border-sky-500/40 bg-sky-500/15 text-sky-300"
                : "border-[#1e2d44] bg-[#0d1522] text-slate-400"
            }`}
          >
            <Code2 className="h-3.5 w-3.5" /> Natural Language → SQL
          </button>
        </div>
      </header>

      {/* Input Box */}
      <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void handleAsk();
          }}
          className="flex flex-col gap-3 sm:flex-row"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={
              mode === "chat"
                ? "Ask about any Indian city, spike drivers, forecasts, or anomalies..."
                : "Describe the analytical query to run against gold/ml/ops tables..."
            }
            className="flex-1 rounded-lg border border-[#1e2d44] bg-[#060b13] px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:border-emerald-500/50 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || question.trim().length < 3}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {loading ? "Analyzing..." : mode === "chat" ? "Ask AirWatch AI" : "Generate & Run SQL"}
          </button>
        </form>

        <div className="mt-3 flex flex-wrap gap-2">
          {(mode === "chat" ? SAMPLE_QUESTIONS : SAMPLE_SQL_PROMPTS).map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => void handleAsk(sample)}
              className="rounded-full border border-[#1e2d44] bg-[#121d2f] px-3 py-1 text-xs text-slate-300 hover:border-emerald-500/40 hover:text-emerald-300"
            >
              {sample}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-950/20 p-4 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* Results */}
      {mode === "chat" ? (
        <div className="space-y-4">
          {chatHistory.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#1e2d44] bg-[#0d1522]/60 p-8 text-center text-xs text-slate-400">
              <Sparkles className="mx-auto mb-2 h-5 w-5 text-emerald-400" />
              Click a sample prompt above or ask your own question. Every answer distinguishes observed warehouse facts from ML forecasts.
            </div>
          ) : (
            chatHistory.map((item, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2d44] pb-3">
                  <div className="text-sm font-semibold text-white">{item.question}</div>
                  <div className="flex items-center gap-2 text-[11px]">
                    <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                      {item.provider}
                    </span>
                    {item.detected_city && (
                      <span className="rounded bg-sky-500/15 px-2 py-0.5 text-sky-300">
                        {item.detected_city}
                      </span>
                    )}
                  </div>
                </div>

                <div className="whitespace-pre-line text-sm leading-relaxed text-slate-200">
                  {item.answer}
                </div>

                <div className="flex flex-wrap gap-2 border-t border-[#1e2d44] pt-2.5 text-[11px] text-slate-400">
                  <span>Sources: {item.sources_used.join(", ") || "none"}</span>
                  {item.citations.length > 0 && (
                    <span>· Knowledge Refs: {item.citations.join(" | ")}</span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      ) : (
        sqlResult && (
          <div className="space-y-4 rounded-xl border border-[#1e2d44] bg-[#0d1522] p-5">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Validated Read-Only SQL ({sqlResult.provider})</span>
              <span>{sqlResult.row_count} rows returned</span>
            </div>
            <pre className="overflow-x-auto rounded-lg border border-[#1e2d44] bg-[#060b13] p-3 text-xs text-emerald-300">
              {sqlResult.sql}
            </pre>
            {sqlResult.error ? (
              <div className="rounded-lg border border-rose-500/30 bg-rose-950/20 p-3 text-xs text-rose-200">
                {sqlResult.error}
              </div>
            ) : sqlResult.rows.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[#1e2d44] text-slate-400">
                    <tr>
                      {Object.keys(sqlResult.rows[0]).map((col) => (
                        <th key={col} className="py-2 pr-3 font-mono">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1e2d44]/60">
                    {sqlResult.rows.map((r, rIdx) => (
                      <tr key={rIdx}>
                        {Object.values(r).map((val, cIdx) => (
                          <td key={cIdx} className="py-2 pr-3 text-slate-200">
                            {val === null || val === undefined ? "—" : String(val)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-xs text-slate-400">Query succeeded with 0 rows.</p>
            )}
          </div>
        )
      )}
    </div>
  );
}
