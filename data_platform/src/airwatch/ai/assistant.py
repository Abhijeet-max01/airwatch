"""Grounded Environmental AI Assistant combining Live Data, RAG, and Optional NL-to-SQL."""

from __future__ import annotations

import json
import re
from typing import Any

from airwatch.ai.knowledge import KnowledgeRetriever
from airwatch.ai.nl2sql import ANALYTICS_SCHEMA_PROMPT, UnsafeSQLError, run_validated_nl_sql
from airwatch.config import get_pipeline_config, get_settings
from airwatch.db import fetch_all
from airwatch.logging_utils import setup_logging

logger = setup_logging("airwatch.ai.assistant")
_retriever = KnowledgeRetriever()


def _detect_city_in_question(question: str) -> str | None:
    cities = list(get_pipeline_config()["cities"].keys())
    q_low = question.lower()
    for city in cities:
        if city.lower() in q_low:
            return city
    return None


def gather_live_context(question: str) -> dict[str, Any]:
    """Fetch grounded facts from Gold, ML, and Ops tables relevant to the user question."""
    city = _detect_city_in_question(question)
    context: dict[str, Any] = {"detected_city": city}

    try:
        context["leaderboard"] = fetch_all(
            """
            SELECT city, avg_pm25, avg_aqi, dominant_aqi_category,
                   pct_days_above_naaqs, usable_stations, total_stations, pollution_rank
            FROM gold.mart_city_leaderboard
            ORDER BY pollution_rank
            LIMIT 15
            """
        )
        context["active_alerts"] = fetch_all(
            """
            SELECT city, severity, title, explanation, created_at
            FROM ops.alerts
            WHERE is_active = TRUE
            ORDER BY created_at DESC
            LIMIT 8
            """
        )
        context["recent_anomalies"] = fetch_all(
            """
            SELECT s.city, s.name AS station_name, a.parameter, a.ts_utc,
                   a.value, a.rolling_median, a.anomaly_reason
            FROM ml.anomaly_events a
            JOIN bronze.raw_stations s ON s.location_id = a.location_id
            WHERE a.is_anomaly = TRUE
            ORDER BY a.ts_utc DESC
            LIMIT 8
            """
        )
        if city:
            context["city_daily_recent"] = fetch_all(
                """
                SELECT reading_date, avg_pm25, peak_pm25, avg_pm10, avg_no2, avg_o3,
                       aqi_value, aqi_category, avg_temp_c, avg_humidity_pct,
                       avg_wind_speed_ms, avg_pblh_m, avg_cams_pm25, hours_reporting
                FROM gold.mart_city_daily
                WHERE city = %s
                ORDER BY reading_date DESC
                LIMIT 14
                """,
                (city,),
            )
            context["city_forecasts"] = fetch_all(
                """
                SELECT horizon_hours, target_ts_utc, model_name, predicted_pm25,
                       lower_ci_pm25, upper_ci_pm25, predicted_aqi, predicted_category,
                       spike_risk_prob, risk_level
                FROM ml.forecasts
                WHERE city = %s
                ORDER BY horizon_hours ASC, issued_at DESC
                LIMIT 4
                """,
                (city,),
            )
            context["city_weather_regimes"] = fetch_all(
                """
                SELECT dispersion_regime, COUNT(*) AS hours,
                       ROUND(AVG(pm25)::numeric, 1) AS avg_pm25,
                       ROUND(AVG(wind_speed_ms)::numeric, 2) AS avg_wind_ms,
                       ROUND(AVG(boundary_layer_height_m)::numeric, 0) AS avg_pblh_m
                FROM gold.mart_weather_pollution
                WHERE city = %s
                GROUP BY dispersion_regime
                ORDER BY avg_pm25 DESC
                """,
                (city,),
            )
        else:
            context["forecasts_snapshot"] = fetch_all(
                """
                SELECT DISTINCT ON (city, horizon_hours)
                    city, horizon_hours, predicted_pm25, predicted_aqi,
                    predicted_category, risk_level, model_name
                FROM ml.forecasts
                WHERE horizon_hours = 24
                ORDER BY city, horizon_hours, issued_at DESC
                """
            )
    except Exception as exc:
        context["db_error"] = str(exc)

    docs = _retriever.retrieve(question, top_k=2)
    context["knowledge_refs"] = [{"title": d.title, "content": d.content} for d in docs]
    return context


def _call_llm(prompt: str) -> tuple[str | None, str]:
    """Call configured Gemini or OpenAI-compatible LLM; return (text, provider_label)."""
    settings = get_settings()
    if settings.gemini_api_key:
        try:
            from google import genai

            client = genai.Client(api_key=settings.gemini_api_key)
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
            )
            if resp.text:
                return resp.text.strip(), f"gemini:{settings.gemini_model}"
        except Exception as exc:
            logger.warning("Gemini API call failed: %s", exc)

    if settings.openai_api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
            resp = client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
            )
            content = resp.choices[0].message.content
            if content:
                return content.strip(), f"openai:{settings.openai_model}"
        except Exception as exc:
            logger.warning("OpenAI-compatible API call failed: %s", exc)

    return None, "deterministic_grounded"


def _deterministic_grounded_answer(question: str, ctx: dict[str, Any]) -> str:
    """Data-grounded fallback response when no external LLM key is configured."""
    if ctx.get("db_error"):
        return (
            f"Unable to query live AirWatch database context: {ctx['db_error']}. "
            "Verify database initialization and ingestion runs first."
        )

    lb = ctx.get("leaderboard") or []
    city = ctx.get("detected_city")
    lines: list[str] = ["### Observed AirWatch Data Summary\n"]

    if city and ctx.get("city_daily_recent"):
        recent = ctx["city_daily_recent"]
        latest = recent[0]
        lines.append(
            f"- **{city} (Latest date `{latest['reading_date']}`):** "
            f"Average PM2.5 = **{latest['avg_pm25']} µg/m³** (Peak {latest['peak_pm25']} µg/m³), "
            f"NAQI = **{latest['aqi_value']} ({latest['aqi_category']})**, "
            f"Wind = **{latest.get('avg_wind_speed_ms')} m/s**, "
            f"Boundary Layer Height = **{latest.get('avg_pblh_m')} m**, "
            f"CAMS Satellite PM2.5 = **{latest.get('avg_cams_pm25')} µg/m³**."
        )
        if ctx.get("city_weather_regimes"):
            top_reg = ctx["city_weather_regimes"][0]
            lines.append(
                f"- **Meteorological Driver:** Under `{top_reg['dispersion_regime']}` "
                f"({top_reg['hours']} hours), {city} averages **{top_reg['avg_pm25']} µg/m³** "
                f"(wind {top_reg['avg_wind_ms']} m/s, PBLH {top_reg['avg_pblh_m']} m)."
            )
        if ctx.get("city_forecasts"):
            lines.append("\n### ML Model Forecast\n")
            for fc in ctx["city_forecasts"][:2]:
                lines.append(
                    f"- **{fc['horizon_hours']}h Horizon ({fc['model_name']}):** "
                    f"**{fc['predicted_pm25']} µg/m³** (80% CI: {fc['lower_ci_pm25']}–{fc['upper_ci_pm25']}), "
                    f"NAQI {fc['predicted_aqi']} ({fc['predicted_category']}), "
                    f"Spike Risk: **{fc['risk_level']}** ({round((fc['spike_risk_prob'] or 0) * 100)}%)."
                )
    elif lb:
        top3 = lb[:3]
        cleanest = sorted(lb, key=lambda r: r["avg_pm25"])[:2]
        lines.append("**Highest 30-day PM2.5 burden:**")
        for r in top3:
            lines.append(
                f"- **#{r['pollution_rank']} {r['city']}:** {r['avg_pm25']} µg/m³ "
                f"(NAQI {r['avg_aqi']} · {r['dominant_aqi_category']}, "
                f"{r['pct_days_above_naaqs']}% days above NAAQS)"
            )
        lines.append("\n**Cleanest monitored cities:**")
        for r in cleanest:
            lines.append(f"- **{r['city']}:** {r['avg_pm25']} µg/m³ ({r['dominant_aqi_category']})")
    else:
        lines.append("- No Gold city analytics rows found yet. Run ingestion and `dbt build` to populate.")

    alerts = ctx.get("active_alerts") or []
    if alerts:
        lines.append("\n### Active Environmental & Sensor Alerts\n")
        for a in alerts[:4]:
            lines.append(f"- **[{a['severity'].upper()}] {a['title']}:** {a['explanation']}")

    refs = ctx.get("knowledge_refs") or []
    if refs:
        lines.append("\n### Domain Context\n")
        lines.append(f"- *{refs[0]['title']}:* {refs[0]['content']}")

    lines.append(
        "\n*(Note: Configure `GEMINI_API_KEY` or `OPENAI_API_KEY` for conversational LLM synthesis over these same grounded database records.)*"
    )
    return "\n".join(lines)


def answer_environmental_question(question: str) -> dict[str, Any]:
    """Answer an environmental question grounded strictly in live DB context & RAG docs."""
    ctx = gather_live_context(question)
    prompt = f"""You are AirWatch AI, an environmental data intelligence analyst.
Answer the user's question ONLY using the verified database records and domain references below.

STRICT RULES:
1. Distinguish clearly between:
   - **Observed Measurements** (from ground OpenAQ / Open-Meteo / CAMS / NASA tables)
   - **ML Predictions** (from ml.forecasts, always mentioning uncertainty/confidence interval)
   - **Physical Explanations** (grounded in meteorology/PBLH/wind/knowledge docs)
2. Never invent numbers, dates, stations, or causes not present in the context.
3. If data for a requested city or timeframe is missing, explicitly say so.

USER QUESTION:
{question}

VERIFIED LIVE CONTEXT (JSON):
{json.dumps(ctx, default=str, indent=2)}
"""
    llm_answer, provider = _call_llm(prompt)
    answer_text = llm_answer or _deterministic_grounded_answer(question, ctx)
    return {
        "question": question,
        "answer": answer_text,
        "provider": provider,
        "detected_city": ctx.get("detected_city"),
        "citations": [r["title"] for r in ctx.get("knowledge_refs", [])],
        "sources_used": [k for k, v in ctx.items() if v and k not in ("detected_city", "knowledge_refs")],
    }


def natural_language_to_sql_answer(question: str) -> dict[str, Any]:
    """Translate a natural-language analytics question into validated read-only SQL and execute it."""
    prompt = f"""You are a PostgreSQL analytics query generator for AirWatch.
Generate ONE safe read-only SELECT query answering the user's question using ONLY the tables below.
Return ONLY raw SQL (no explanation, no comments). Include explicit schema names (`gold.`, `ml.`, `ops.`, `silver.`) and a LIMIT <= 50.

{ANALYTICS_SCHEMA_PROMPT}

User question: {question}
"""
    sql_text, provider = _call_llm(prompt)
    if not sql_text:
        # Deterministic fallback templates for common analytical intents
        q = question.lower()
        if "anomal" in q or "stuck" in q or "sensor" in q:
            sql_text = (
                "SELECT city, station_name, quality_note, coverage, stuck_share, reliability_score "
                "FROM gold.mart_station_reliability ORDER BY reliability_score ASC LIMIT 20"
            )
        elif "forecast" in q or "tomorrow" in q or "predict" in q:
            sql_text = (
                "SELECT city, horizon_hours, target_ts_utc, predicted_pm25, lower_ci_pm25, upper_ci_pm25, "
                "predicted_category, risk_level FROM ml.forecasts ORDER BY target_ts_utc DESC, city LIMIT 30"
            )
        elif "weather" in q or "wind" in q or "pblh" in q or "boundary" in q:
            sql_text = (
                "SELECT dispersion_regime, COUNT(*) AS hours, ROUND(AVG(pm25)::numeric, 1) AS avg_pm25, "
                "ROUND(AVG(wind_speed_ms)::numeric, 2) AS avg_wind_ms "
                "FROM gold.mart_weather_pollution GROUP BY dispersion_regime ORDER BY avg_pm25 DESC LIMIT 20"
            )
        else:
            sql_text = (
                "SELECT pollution_rank, city, avg_pm25, avg_aqi, dominant_aqi_category, "
                "pct_days_above_naaqs, usable_stations FROM gold.mart_city_leaderboard "
                "ORDER BY pollution_rank ASC LIMIT 20"
            )
        provider = "template_fallback"

    try:
        exec_res = run_validated_nl_sql(sql_text)
        return {
            "question": question,
            "provider": provider,
            "sql": exec_res["sql"],
            "row_count": exec_res["row_count"],
            "rows": exec_res["rows"],
            "error": None,
        }
    except UnsafeSQLError as exc:
        return {
            "question": question,
            "provider": provider,
            "sql": re.sub(r"\s+", " ", sql_text).strip(),
            "row_count": 0,
            "rows": [],
            "error": f"Blocked by SQL safety guardrail: {exc}",
        }
