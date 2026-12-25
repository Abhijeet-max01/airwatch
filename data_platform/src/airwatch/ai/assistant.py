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


def _detect_cities_in_question(question: str) -> list[str]:
    cities = list(get_pipeline_config()["cities"].keys())
    q_low = question.lower()
    return [city for city in cities if city.lower() in q_low]


def gather_live_context(question: str) -> dict[str, Any]:
    """Fetch grounded facts from Gold, ML, and Ops tables relevant to the user question."""
    matched_cities = _detect_cities_in_question(question)
    primary_city = matched_cities[0] if matched_cities else None
    context: dict[str, Any] = {
        "detected_city": primary_city,
        "detected_cities": matched_cities,
    }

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
        context["latest_conditions"] = fetch_all(
            """
            SELECT DISTINCT ON (city)
                city, ts_ist, pm25, pm10, no2, o3, aqi_value, aqi_category,
                is_official_naqi, temperature_c, apparent_temperature_c,
                humidity_pct, wind_speed_ms, precipitation_mm,
                boundary_layer_height_m, cams_pm25
            FROM gold.mart_city_hourly
            WHERE pm25 IS NOT NULL
            ORDER BY city, ts_utc DESC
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
        context["recent_events"] = fetch_all(
            """
            SELECT DISTINCT ON (event_id)
                title, category, status, event_date_ist, city AS nearest_city,
                distance_km, next_day_pm25_delta
            FROM gold.mart_spatial_events_impact
            ORDER BY event_id, distance_km ASC
            LIMIT 6
            """
        )
        if matched_cities:
            context["city_daily_recent"] = fetch_all(
                """
                SELECT city, reading_date, avg_pm25, peak_pm25, avg_pm10, avg_no2, avg_o3,
                       aqi_value, aqi_category, avg_temp_c, avg_feels_like_c, avg_humidity_pct,
                       avg_wind_speed_ms, avg_pblh_m, total_precip_mm, avg_cams_pm25, hours_reporting
                FROM gold.mart_city_daily
                WHERE city = ANY(%s)
                ORDER BY reading_date DESC, city ASC
                LIMIT 28
                """,
                (matched_cities,),
            )
            context["city_forecasts"] = fetch_all(
                """
                SELECT DISTINCT ON (city, horizon_hours)
                    city, horizon_hours, target_ts_utc, model_name, predicted_pm25,
                    lower_ci_pm25, upper_ci_pm25, predicted_aqi, predicted_category,
                    spike_risk_prob, risk_level
                FROM ml.forecasts
                WHERE city = ANY(%s)
                ORDER BY city, horizon_hours ASC, issued_at DESC
                """,
                (matched_cities,),
            )
            context["city_weather_regimes"] = fetch_all(
                """
                SELECT city, dispersion_regime, COUNT(*) AS hours,
                       ROUND(AVG(pm25)::numeric, 1) AS avg_pm25,
                       ROUND(AVG(wind_speed_ms)::numeric, 2) AS avg_wind_ms,
                       ROUND(AVG(boundary_layer_height_m)::numeric, 0) AS avg_pblh_m
                FROM gold.mart_weather_pollution
                WHERE city = ANY(%s)
                GROUP BY city, dispersion_regime
                ORDER BY city, avg_pm25 DESC
                """,
                (matched_cities,),
            )
        else:
            context["forecasts_snapshot"] = fetch_all(
                """
                SELECT DISTINCT ON (city, horizon_hours)
                    city, horizon_hours, predicted_pm25, predicted_aqi,
                    predicted_category, risk_level, spike_risk_prob, model_name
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
    if settings.gemini_api_key and settings.gemini_api_key.lower() not in ("disabled", "none"):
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

    if settings.openai_api_key and settings.openai_api_key.lower() not in ("disabled", "none"):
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


def _build_supporting_table(question: str, ctx: dict[str, Any]) -> list[dict[str, Any]]:
    q = question.lower()
    if ("anomal" in q or "station" in q or "suspicious" in q) and ctx.get("recent_anomalies"):
        return [
            {
                "City": r["city"],
                "Station": r["station_name"][:32],
                "Value": r["value"],
                "Local Median": round(float(r["rolling_median"]), 1) if r.get("rolling_median") else "—",
                "Reason": r["anomaly_reason"],
            }
            for r in ctx["recent_anomalies"][:6]
        ]
    if ("event" in q or "dust" in q or "fire" in q) and ctx.get("recent_events"):
        return [
            {
                "Event": r["title"][:36],
                "Type": r["category"],
                "Nearest City": r["nearest_city"],
                "Distance (km)": r["distance_km"],
                "Next-Day PM2.5 Delta": r.get("next_day_pm25_delta") or "—",
            }
            for r in ctx["recent_events"][:6]
        ]
    if ctx.get("city_daily_recent"):
        return [
            {
                "City": r["city"],
                "Date": str(r["reading_date"]),
                "PM2.5 (µg/m³)": r["avg_pm25"],
                "Wind (m/s)": r.get("avg_wind_speed_ms"),
                "Mixing Layer (m)": r.get("avg_pblh_m"),
                "Rain (mm)": r.get("total_precip_mm"),
            }
            for r in ctx["city_daily_recent"][:7]
        ]
    if ctx.get("leaderboard"):
        return [
            {
                "Rank": r["pollution_rank"],
                "City": r["city"],
                "30d PM2.5": r["avg_pm25"],
                "Category": r["dominant_aqi_category"],
                "% > NAAQS": r["pct_days_above_naaqs"],
            }
            for r in ctx["leaderboard"][:7]
        ]
    return []


def _deterministic_grounded_answer(question: str, ctx: dict[str, Any]) -> str:
    """Plain-language data-grounded response when no external LLM key is configured."""
    if ctx.get("db_error"):
        return (
            f"Unable to query live AirWatch database context: {ctx['db_error']}. "
            "Verify database initialization and ingestion runs first."
        )

    lb = ctx.get("leaderboard") or []
    cities = ctx.get("detected_cities") or []
    q_low = question.lower()
    lines: list[str] = ["Observed Measurements & Evidence\n"]

    if cities and ctx.get("city_daily_recent"):
        for city in cities[:2]:
            rows = [r for r in ctx["city_daily_recent"] if r["city"] == city]
            if not rows:
                continue
            latest = rows[0]
            lines.append(
                f"• {city} (latest complete day {latest['reading_date']}): "
                f"Fine particles (PM2.5) averaged {latest['avg_pm25']} µg/m³ (peak {latest['peak_pm25']} µg/m³), "
                f"weather averaged {latest.get('avg_temp_c')}°C (feels like {latest.get('avg_feels_like_c')}°C), "
                f"wind {latest.get('avg_wind_speed_ms')} m/s, rain {latest.get('total_precip_mm')} mm, "
                f"mixing height {latest.get('avg_pblh_m')} m, satellite CAMS {latest.get('avg_cams_pm25')} µg/m³."
            )
            regimes = [rg for rg in (ctx.get("city_weather_regimes") or []) if rg["city"] == city]
            if regimes:
                top_reg = regimes[0]
                lines.append(
                    f"  Weather pattern: Under '{top_reg['dispersion_regime']}' ({top_reg['hours']} hours), "
                    f"{city} averaged {top_reg['avg_pm25']} µg/m³ PM2.5."
                )

        if ctx.get("city_forecasts"):
            lines.append("\nModel Predictions (With Uncertainty)\n")
            for fc in ctx["city_forecasts"][:6]:
                lines.append(
                    f"• {fc['city']} +{fc['horizon_hours']}h ({fc['model_name']}): "
                    f"{fc['predicted_pm25']} µg/m³ (80% range: {fc['lower_ci_pm25']}–{fc['upper_ci_pm25']}), "
                    f"spike risk {fc['risk_level']} ({round((fc['spike_risk_prob'] or 0) * 100)}%)."
                )
    elif "anomal" in q_low or "station" in q_low or "suspicious" in q_low:
        anoms = ctx.get("recent_anomalies") or []
        if anoms:
            for a in anoms[:5]:
                lines.append(
                    f"• {a['city']} — {a['station_name']}: reported {a['value']} {a['parameter']} "
                    f"at {a['ts_utc']} vs local median {a['rolling_median']} ({a['anomaly_reason']})."
                )
        else:
            lines.append("• No recent anomalous station spikes found in the active window.")
    elif "event" in q_low or "dust" in q_low or "fire" in q_low:
        evs = ctx.get("recent_events") or []
        if evs:
            for e in evs[:5]:
                lines.append(
                    f"• {e['title']} ({e['category']} on {e['event_date_ist']}): "
                    f"{e['distance_km']} km from {e['nearest_city']} "
                    f"(next-day PM2.5 change: {e.get('next_day_pm25_delta') or 'unavailable'})."
                )
        else:
            lines.append("• No NASA EONET wildfire or dust events recorded within 600 km recently.")
    elif lb:
        top3 = lb[:3]
        cleanest = sorted(lb, key=lambda r: float(r["avg_pm25"]))[:2]
        lines.append("Highest 30-day average fine-particle (PM2.5) burden:")
        for r in top3:
            lines.append(
                f"• #{r['pollution_rank']} {r['city']}: {r['avg_pm25']} µg/m³ "
                f"(Estimated AQI {r['avg_aqi']} · {r['dominant_aqi_category']}, "
                f"{r['pct_days_above_naaqs']}% of days above India's 60 µg/m³ limit)"
            )
        lines.append("\nCleanest monitored cities:")
        for r in cleanest:
            lines.append(f"• {r['city']}: {r['avg_pm25']} µg/m³ ({r['dominant_aqi_category']})")

    alerts = ctx.get("active_alerts") or []
    if alerts:
        lines.append("\nActive Alerts\n")
        for a in alerts[:3]:
            lines.append(f"• [{a['severity'].upper()}] {a['title']} — {a['explanation']}")

    refs = ctx.get("knowledge_refs") or []
    if refs:
        lines.append("\nDomain Guidance\n")
        lines.append(f"• {refs[0]['title']}: {refs[0]['content']}")

    return "\n".join(lines)


def answer_environmental_question(question: str) -> dict[str, Any]:
    """Answer an environmental question grounded strictly in live DB context & RAG docs."""
    ctx = gather_live_context(question)
    prompt = f"""You are AirWatch AI, an environmental intelligence analyst serving both the general public and technical researchers.
Answer the user's question ONLY using the verified database records and domain references below.

STRICT RULES:
1. Write clearly in plain, readable language (avoid raw markdown code symbols like backticks/asterisks if unnecessary, and explain technical terms plainly).
2. Distinguish clearly between:
   - Observed Measurements (ground sensors, weather, satellite CAMS, NASA EONET)
   - Model Predictions (ml.forecasts, always include the 80% uncertainty range)
   - Possible Explanations (supported by meteorology/PBLH/wind, without claiming unverified causality)
3. Cite exact dates/timestamps present in the data. If data is missing or outdated, say so explicitly.

USER QUESTION:
{question}

VERIFIED LIVE CONTEXT (JSON):
{json.dumps(ctx, default=str, indent=2)}
"""
    llm_answer, provider = _call_llm(prompt)
    answer_text = llm_answer or _deterministic_grounded_answer(question, ctx)
    table_rows = _build_supporting_table(question, ctx)
    city = ctx.get("detected_city")
    follow_ups = [
        f"What weather patterns are driving {city}'s air quality?" if city else "How does wind speed affect PM2.5 across India?",
        f"What is the 24h and 48h forecast for {city or 'Delhi'}?",
        "Which monitoring stations reported unusual readings recently?",
    ]
    return {
        "question": question,
        "answer": answer_text,
        "provider": provider,
        "detected_city": city,
        "table_rows": table_rows,
        "follow_up_questions": follow_ups,
        "citations": [r["title"] for r in ctx.get("knowledge_refs", [])],
        "sources_used": [
            k
            for k, v in ctx.items()
            if v and k not in ("detected_city", "detected_cities", "knowledge_refs")
        ],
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
        elif "event" in q or "fire" in q or "dust" in q:
            sql_text = (
                "SELECT title, category, event_date_ist, city, distance_km, city_pm25_event_day, next_day_pm25_delta "
                "FROM gold.mart_spatial_events_impact ORDER BY event_date_ist DESC, distance_km ASC LIMIT 20"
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
