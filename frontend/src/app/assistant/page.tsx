"use client";

import { FormEvent, useState } from "react";
import {
  Bot,
  Code2,
  Database,
  Send,
  ShieldCheck,
  Sparkles,
  Table as TableIcon,
} from "lucide-react";

import { API_BASE_URL, apiFetch } from "@/lib/api";

interface AssistantResponse {
  question: string;
  answer: string;
  provider: string;
  detected_city: string | null;
  table_rows: Record<string, string | number | null>[];
  follow_up_questions: string[];
  citations: string[];
  sources_used: string[];
}

interface NL2SQLResponse {
  question: string;
  provider: string;
  sql: string;
  row_count: number;
  rows: Record<string, string | number | null>[];
  error: string | null;
}

interface ChatTurn {
  id: string;
  question: string;
  response?: AssistantResponse;
  error?: string;
  pending?: boolean;
}

const PROMPT_GROUPS = [
  {
    topic: "Air Quality & Comparisons",
    prompts: [
      "Why is pollution elevated in Delhi right now?",
      "Compare Delhi and Mumbai air quality and weather over recent days",
      "Which monitored cities have the worst 30-day PM2.5 trends?",
    ],
  },
  {
    topic: "Weather & Forecasts",
    prompts: [
      "How do wind speed and mixing height affect pollution in Ludhiana?",
      "What is the 24h and 48h PM2.5 forecast for Patna?",
      "Which monitoring stations reported unusual readings recently?",
    ],
  },
];

const NL2SQL_PROMPTS = [
  "Show top 10 cities by 30-day average PM2.5 and days above NAAQS",
  "List monitoring stations with the lowest reliability scores",
  "Show recent weather dispersion regimes and average PM2.5",
  "Show latest 24h and 48h forecasts across Indian cities",
];

function formatCell(val: unknown): string {
  if (val === null || val === undefined) return "—";
  if (typeof val === "number") return Number.isInteger(val) ? String(val) : val.toFixed(2);
  return String(val);
}

export default function AssistantPage() {
  const [mode, setMode] = useState<"assistant" | "nl2sql">("assistant");
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);

  const [sqlQuestion, setSqlQuestion] = useState("");
  const [sqlLoading, setSqlLoading] = useState(false);
  const [sqlResult, setSqlResult] = useState<NL2SQLResponse | null>(null);
  const [sqlError, setSqlError] = useState<string | null>(null);

  async function askQuestion(qText: string) {
    const trimmed = qText.trim();
    if (!trimmed) return;
    const id = `${Date.now()}-${Math.random()}`;
    setQuestion("");
    setTurns((prev) => [...prev, { id, question: trimmed, pending: true }]);

    try {
      const res = await apiFetch<AssistantResponse>("/api/v1/ai/ask", {
        method: "POST",
        body: JSON.stringify({ question: trimmed }),
      });
      setTurns((prev) =>
        prev.map((t) => (t.id === id ? { ...t, pending: false, response: res } : t))
      );
    } catch (err) {
      setTurns((prev) =>
        prev.map((t) =>
          t.id === id
            ? {
                ...t,
                pending: false,
                error: err instanceof Error ? err.message : "Assistant request failed.",
              }
            : t
        )
      );
    }
  }

  async function handleAskSubmit(e: FormEvent) {
    e.preventDefault();
    await askQuestion(question);
  }

  async function runSqlQuery(qText: string) {
    const trimmed = qText.trim();
    if (!trimmed) return;
    setSqlQuestion(trimmed);
    setSqlLoading(true);
    setSqlError(null);
    try {
      const res = await apiFetch<NL2SQLResponse>("/api/v1/ai/nl2sql", {
        method: "POST",
        body: JSON.stringify({ question: trimmed }),
      });
      setSqlResult(res);
    } catch (err) {
      setSqlError(err instanceof Error ? err.message : "NL-to-SQL request failed.");
    } finally {
      setSqlLoading(false);
    }
  }

  function handleSqlSubmit(e: FormEvent) {
    e.preventDefault();
    runSqlQuery(sqlQuestion);
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              <Sparkles className="h-3.5 w-3.5" />
              Data-Grounded Environmental Intelligence
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
              AI Assistant & Natural-Language Explorer
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Ask questions in plain English backed by live AirWatch observations, weather
              telemetry, ML forecasts, and NASA EONET hazard records—or query the analytics tables
              with guardrailed read-only SQL.
            </p>
          </div>

          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1">
            <button
              onClick={() => setMode("assistant")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                mode === "assistant"
                  ? "bg-white text-slate-900 shadow-2xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Bot className="h-3.5 w-3.5" />
              Environmental Assistant
            </button>
            <button
              onClick={() => setMode("nl2sql")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                mode === "nl2sql"
                  ? "bg-white text-slate-900 shadow-2xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Database className="h-3.5 w-3.5" />
              NL-to-SQL Explorer
            </button>
          </div>
        </div>
      </section>

      {mode === "assistant" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="space-y-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900">Suggested Investigations</h2>
              <p className="mt-1 text-xs text-slate-500">
                Select any question to inspect live city data, weather drivers, and forecasts.
              </p>

              <div className="mt-4 space-y-4">
                {PROMPT_GROUPS.map((grp) => (
                  <div key={grp.topic}>
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      {grp.topic}
                    </p>
                    <div className="mt-2 space-y-2">
                      {grp.prompts.map((p) => (
                        <button
                          key={p}
                          onClick={() => askQuestion(p)}
                          className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-left text-xs font-medium text-slate-800 transition hover:border-teal-300 hover:bg-teal-50/50"
                        >
                          {p}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-xs text-sky-900">
              <div className="flex items-center gap-1.5 font-semibold">
                <ShieldCheck className="h-4 w-4 text-sky-700" />
                Zero-Fabrication Grounding
              </div>
              <p className="mt-1 leading-relaxed">
                Every answer retrieves live rows from the AirWatch warehouse before generating prose,
                distinguishing observed measurements from ML forecasts and weather associations.
              </p>
            </div>
          </div>

          <div className="flex flex-col gap-4 lg:col-span-2">
            <form
              onSubmit={handleAskSubmit}
              className="flex gap-2 rounded-2xl border border-slate-200 bg-white p-3 shadow-xs"
            >
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask about a city, weather factor, forecast, or unusual sensor..."
                className="flex-1 bg-transparent px-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
              />
              <button
                type="submit"
                disabled={!question.trim()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" />
                Ask
              </button>
            </form>

            {turns.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
                <Bot className="mx-auto mb-3 h-7 w-7 text-teal-700" />
                <h3 className="text-sm font-semibold text-slate-900">
                  Start an Environmental Investigation
                </h3>
                <p className="mx-auto mt-1 max-w-md text-xs text-slate-500">
                  Pick a suggested prompt on the left or type your own question above. Answers
                  include supporting evidence tables and follow-up suggestions.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                {turns.map((turn) => (
                  <div
                    key={turn.id}
                    className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
                  >
                    <p className="text-sm font-bold text-slate-900">{turn.question}</p>

                    {turn.pending && (
                      <p className="mt-3 text-xs text-slate-500">
                        Retrieving live telemetry, weather regimes, and forecasts...
                      </p>
                    )}

                    {turn.error && (
                      <p className="mt-3 rounded-xl bg-rose-50 p-3 text-xs text-rose-800">
                        {turn.error}
                      </p>
                    )}

                    {turn.response && (
                      <div className="mt-3 space-y-4">
                        <div className="flex flex-wrap items-center gap-2 text-[11px]">
                          <span className="rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 font-semibold text-teal-800">
                            Engine: {turn.response.provider.replace(/_/g, " ")}
                          </span>
                          {turn.response.detected_city && (
                            <span className="rounded-full border border-sky-200 bg-sky-50 px-2.5 py-0.5 font-semibold text-sky-800">
                              City Focus: {turn.response.detected_city}
                            </span>
                          )}
                          {turn.response.sources_used.slice(0, 4).map((src) => (
                            <span
                              key={src}
                              className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600"
                            >
                              {src.replace(/_/g, " ")}
                            </span>
                          ))}
                        </div>

                        <div className="whitespace-pre-line text-sm leading-relaxed text-slate-700">
                          {turn.response.answer}
                        </div>

                        {turn.response.table_rows && turn.response.table_rows.length > 0 && (
                          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                              <TableIcon className="h-3.5 w-3.5 text-teal-700" />
                              Supporting Data Table
                            </div>
                            <div className="overflow-x-auto">
                              <table className="w-full text-left text-xs">
                                <thead>
                                  <tr className="border-b border-slate-200 text-slate-500">
                                    {Object.keys(turn.response.table_rows[0]).map((col) => (
                                      <th key={col} className="pb-1.5 pr-3 font-semibold">
                                        {col}
                                      </th>
                                    ))}
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-200/70">
                                  {turn.response.table_rows.map((row, rIdx) => (
                                    <tr key={rIdx}>
                                      {Object.values(row).map((val, cIdx) => (
                                        <td key={cIdx} className="py-1.5 pr-3 text-slate-800">
                                          {formatCell(val)}
                                        </td>
                                      ))}
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        )}

                        {turn.response.follow_up_questions?.length > 0 && (
                          <div className="flex flex-wrap gap-2 pt-1">
                            {turn.response.follow_up_questions.map((fq) => (
                              <button
                                key={fq}
                                onClick={() => askQuestion(fq)}
                                className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-teal-300 hover:bg-teal-50"
                              >
                                {fq}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Read-Only Natural-Language-to-SQL Explorer
                </h2>
                <p className="text-xs text-slate-500">
                  Queries are AST-validated (`SELECT` only), restricted to analytics schemas, and
                  capped at 50 rows.
                </p>
              </div>
              <a
                href={`${API_BASE_URL}/docs`}
                target="_blank"
                rel="noreferrer"
                className="text-xs font-semibold text-sky-700 hover:underline"
              >
                Open Backend API Docs →
              </a>
            </div>

            <form onSubmit={handleSqlSubmit} className="mt-4 flex gap-2">
              <input
                type="text"
                value={sqlQuestion}
                onChange={(e) => setSqlQuestion(e.target.value)}
                placeholder="e.g. Show top 10 cities by 30-day average PM2.5..."
                className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-teal-700 focus:outline-none"
              />
              <button
                type="submit"
                disabled={sqlLoading || !sqlQuestion.trim()}
                className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {sqlLoading ? "Running..." : "Run Safe Query"}
              </button>
            </form>

            <div className="mt-3 flex flex-wrap gap-2">
              {NL2SQL_PROMPTS.map((sp) => (
                <button
                  key={sp}
                  onClick={() => runSqlQuery(sp)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-100"
                >
                  {sp}
                </button>
              ))}
            </div>
          </div>

          {sqlError && (
            <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
              {sqlError}
            </div>
          )}

          {sqlResult && (
            <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="inline-flex items-center gap-1.5 font-semibold text-slate-900">
                  <Code2 className="h-4 w-4 text-teal-700" />
                  Validated Read-Only SQL ({sqlResult.row_count} rows)
                </span>
                <span className="text-slate-500">Generator: {sqlResult.provider}</span>
              </div>

              <pre className="overflow-x-auto rounded-xl bg-slate-900 p-3 text-xs text-slate-100">
                {sqlResult.sql}
              </pre>

              {sqlResult.error ? (
                <p className="text-xs font-medium text-rose-700">{sqlResult.error}</p>
              ) : sqlResult.rows.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500">
                        {Object.keys(sqlResult.rows[0]).map((col) => (
                          <th key={col} className="pb-2 pr-4 font-semibold">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {sqlResult.rows.map((row, idx) => (
                        <tr key={idx}>
                          {Object.values(row).map((val, cIdx) => (
                            <td key={cIdx} className="py-2 pr-4 text-slate-800">
                              {formatCell(val)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-xs text-slate-500">Query returned 0 rows.</p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
