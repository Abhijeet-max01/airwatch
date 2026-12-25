"""Automated Daily, Weekly & City Environmental Briefings persisted in `app.ai_reports`."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from airwatch.ai.assistant import _call_llm
from airwatch.db import fetch_all, fetch_one, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run

logger = setup_logging("airwatch.ai.reports")


def generate_daily_briefing(city: str | None = None, period: str = "daily") -> dict[str, Any]:
    """Generate a structured daily/weekly or city-specific environmental briefing grounded in Gold/ML/Ops."""
    lookback_days = 7 if period == "weekly" else 1

    with track_pipeline_run(f"ai_{period}_briefing", source_name="gold+ml+ops") as tracker:
        leaderboard = fetch_all(
            """
            SELECT city, avg_pm25, avg_aqi, dominant_aqi_category,
                   pct_days_above_naaqs, pollution_rank, usable_stations, total_stations
            FROM gold.mart_city_leaderboard
            ORDER BY pollution_rank
            LIMIT 15
            """
        )
        city_clean = city.strip() if city and city.strip() else None
        weather_now = fetch_all(
            """
            SELECT DISTINCT ON (city)
                city, ts_ist, pm25, aqi_value, aqi_category, temperature_c,
                apparent_temperature_c, humidity_pct, wind_speed_ms,
                precipitation_mm, boundary_layer_height_m
            FROM gold.mart_city_hourly
            WHERE pm25 IS NOT NULL
              AND (%s::text IS NULL OR LOWER(city) = LOWER(%s::text))
            ORDER BY city, ts_utc DESC
            """,
            (city_clean, city_clean),
        )
        period_comparison = fetch_all(
            """
            SELECT
                city,
                ROUND(AVG(avg_pm25) FILTER (WHERE reading_date >= CURRENT_DATE - %s)::numeric, 1) AS recent_pm25,
                ROUND(AVG(avg_pm25) FILTER (WHERE reading_date < CURRENT_DATE - %s AND reading_date >= CURRENT_DATE - %s)::numeric, 1) AS prev_pm25
            FROM gold.mart_city_daily
            WHERE (%s::text IS NULL OR LOWER(city) = LOWER(%s::text))
            GROUP BY city
            ORDER BY recent_pm25 DESC NULLS LAST
            LIMIT 10
            """,
            (lookback_days, lookback_days, lookback_days * 2, city_clean, city_clean),
        )
        alerts = fetch_all(
            """
            SELECT city, severity, title, explanation
            FROM ops.alerts
            WHERE is_active = TRUE
              AND (%s::text IS NULL OR LOWER(city) = LOWER(%s::text))
            ORDER BY created_at DESC
            LIMIT 10
            """,
            (city_clean, city_clean),
        )
        forecasts = fetch_all(
            """
            SELECT DISTINCT ON (city)
                city, predicted_pm25, lower_ci_pm25, upper_ci_pm25,
                predicted_aqi, predicted_category, risk_level, spike_risk_prob, model_name
            FROM ml.forecasts
            WHERE horizon_hours = 24
              AND (%s::text IS NULL OR LOWER(city) = LOWER(%s::text))
            ORDER BY city, issued_at DESC
            """,
            (city_clean, city_clean),
        )
        events = fetch_all(
            """
            SELECT DISTINCT ON (event_id)
                title, category, event_date_ist, city AS nearest_city, distance_km, next_day_pm25_delta
            FROM gold.mart_spatial_events_impact
            WHERE (%s::text IS NULL OR LOWER(city) = LOWER(%s::text))
            ORDER BY event_id, distance_km ASC
            LIMIT 5
            """,
            (city_clean, city_clean),
        )
        station_health = fetch_one(
            """
            SELECT COUNT(*) FILTER (WHERE is_usable) AS usable,
                   COUNT(*) AS total,
                   ROUND(AVG(reliability_score)::numeric, 1) AS avg_score
            FROM gold.mart_station_reliability
            WHERE (%s::text IS NULL OR LOWER(city) = LOWER(%s::text))
            """,
            (city_clean, city_clean),
        )
        dq = fetch_all(
            """
            SELECT DISTINCT ON (check_name) check_name, status, observed_value, run_ts
            FROM ops.dq_checks
            ORDER BY check_name, run_ts DESC
            """
        )

        snapshot = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "period": period,
            "city_scope": city or "All Monitored Indian Cities",
            "leaderboard": leaderboard,
            "weather_now": weather_now,
            "period_comparison": period_comparison,
            "alerts": alerts,
            "forecasts_24h": forecasts,
            "events": events,
            "station_health": station_health,
            "dq_checks": dq,
        }

        prompt = f"""Generate a crisp, reader-friendly {period.upper()} Environmental Intelligence Briefing for AirWatch ({city or 'India Overview'}).
Write clear plain-language prose (do NOT output raw database table names, SQL identifiers, or programming jargon to the reader).
Cover:
1. Executive Summary & Period-over-Period Changes
2. Air Quality & Weather Conditions (including wind & atmospheric mixing conditions)
3. 24-Hour Forecasts & Potential Spike Risks (include uncertainty ranges)
4. Environmental Events & Monitoring Network Health
5. Practical Public Guidance

Use ONLY the verified JSON metrics below:
{json.dumps(snapshot, default=str, indent=2)}
"""
        llm_md, provider = _call_llm(prompt)

        if not llm_md:
            today_str = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
            scope_label = city or "India"
            lines = [f"AirWatch {period.capitalize()} Environmental Briefing — {scope_label} ({today_str})\n"]

            lines.append("1. Executive Summary & Current Conditions")
            if weather_now:
                w = weather_now[0]
                if city:
                    lines.append(
                        f"• {city} latest ground reading: {w['pm25']} µg/m³ fine particles (Estimated AQI {w['aqi_value']} · {w['aqi_category']}), "
                        f"temperature {w.get('temperature_c')}°C (feels like {w.get('apparent_temperature_c')}°C), "
                        f"wind {w.get('wind_speed_ms')} m/s, mixing layer {w.get('boundary_layer_height_m')} m."
                    )
                elif leaderboard:
                    worst, best = leaderboard[0], leaderboard[-1]
                    lines.append(
                        f"• Highest 30-day average: {worst['city']} ({worst['avg_pm25']} µg/m³, {worst['dominant_aqi_category']})."
                    )
                    lines.append(
                        f"• Cleanest monitored city: {best['city']} ({best['avg_pm25']} µg/m³, {best['dominant_aqi_category']})."
                    )

            if period_comparison:
                lines.append(f"\n2. Change vs. Previous {lookback_days}-Day Window")
                for pc in period_comparison[:5]:
                    if pc.get("recent_pm25") is not None and pc.get("prev_pm25") is not None:
                        diff = round(float(pc["recent_pm25"]) - float(pc["prev_pm25"]), 1)
                        lines.append(
                            f"• {pc['city']}: {pc['recent_pm25']} µg/m³ vs {pc['prev_pm25']} µg/m³ earlier ({diff:+.1f} µg/m³)."
                        )

            if alerts:
                lines.append("\n3. Active Alerts & Potential Risks")
                for a in alerts[:5]:
                    lines.append(f"• [{a['severity'].upper()}] {a['title']} — {a['explanation']}")

            if forecasts:
                lines.append("\n4. 24-Hour Outlook & Uncertainty")
                for f in forecasts[:6]:
                    lines.append(
                        f"• {f['city']}: {f['predicted_pm25']} µg/m³ (80% range: {f['lower_ci_pm25']}–{f['upper_ci_pm25']}), "
                        f"{f['predicted_category']}, spike risk {f['risk_level']}."
                    )

            if events:
                lines.append("\n5. Regional Environmental Events (NASA EONET)")
                for ev in events[:3]:
                    lines.append(
                        f"• {ev['title']} ({ev['category']} on {ev['event_date_ist']}): {ev['distance_km']} km from {ev['nearest_city']}."
                    )

            if station_health:
                lines.append("\n6. Monitoring Network & Data Quality")
                lines.append(
                    f"• Active usable stations: {station_health['usable']}/{station_health['total']} "
                    f"(average reliability score: {station_health['avg_score']}%)."
                )
            for c in dq:
                lines.append(f"• Quality gate '{c['check_name']}': {c['status'].upper()} ({c['observed_value']}).")

            lines.append("\n7. Practical Environmental Guidance")
            lines.append(
                "• Sensitive groups (children, elderly, respiratory/cardiac patients) should limit strenuous outdoor exertion where PM2.5 exceeds 60 µg/m³."
            )
            llm_md = "\n".join(lines)

        report_id = str(uuid.uuid4())
        title = (
            f"{period.capitalize()} Briefing ({city}) — {datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
            if city
            else f"India {period.capitalize()} Environmental Briefing — {datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
        )

        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO app.ai_reports
                        (report_id, report_type, city, title, summary_markdown, metrics_snapshot, provider)
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                    """,
                    (
                        report_id,
                        f"{period}_briefing",
                        city,
                        title,
                        llm_md,
                        json.dumps(snapshot, default=str),
                        provider,
                    ),
                )
            conn.commit()

        tracker.add_metric("report_id", report_id)
        return {
            "report_id": report_id,
            "report_type": f"{period}_briefing",
            "city": city,
            "period": period,
            "title": title,
            "summary_markdown": llm_md,
            "metrics_snapshot": snapshot,
            "provider": provider,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
