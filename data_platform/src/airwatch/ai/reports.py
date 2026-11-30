"""Automated AI Environmental Briefings & Reports persisted in `app.ai_reports`."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from airwatch.ai.assistant import _call_llm
from airwatch.db import fetch_all, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run

logger = setup_logging("airwatch.ai.reports")


def generate_daily_briefing(city: str | None = None) -> dict[str, Any]:
    """Generate a structured daily environmental intelligence report grounded in Gold/ML/Ops."""
    with track_pipeline_run("ai_daily_briefing", source_name="gold+ml+ops") as tracker:
        leaderboard = fetch_all(
            """
            SELECT city, avg_pm25, avg_aqi, dominant_aqi_category,
                   pct_days_above_naaqs, pollution_rank, usable_stations, total_stations
            FROM gold.mart_city_leaderboard
            ORDER BY pollution_rank
            LIMIT 15
            """
        )
        alerts = fetch_all(
            """
            SELECT city, severity, title, explanation
            FROM ops.alerts
            WHERE is_active = TRUE
            ORDER BY created_at DESC
            LIMIT 10
            """
        )
        forecasts = fetch_all(
            """
            SELECT DISTINCT ON (city)
                city, predicted_pm25, lower_ci_pm25, upper_ci_pm25,
                predicted_aqi, predicted_category, risk_level, model_name
            FROM ml.forecasts
            WHERE horizon_hours = 24
            ORDER BY city, issued_at DESC
            """
        )
        dq = fetch_all(
            """
            SELECT check_name, status, observed_value
            FROM ops.dq_checks
            ORDER BY run_ts DESC
            LIMIT 5
            """
        )

        snapshot = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "city_scope": city or "All Monitored Cities",
            "leaderboard": leaderboard,
            "alerts": alerts,
            "forecasts_24h": forecasts,
            "dq_checks": dq,
        }

        prompt = f"""Generate a crisp, executive Daily Environmental Intelligence Briefing in Markdown for AirWatch.
Include sections:
1. Executive Summary (worst & cleanest cities, NAAQS exceedances)
2. Active Alerts & Sensor Data Quality
3. 24-Hour ML Forecast Outlook (with uncertainty bands)
4. Recommended Public Health & Urban Actions

Use ONLY the verified JSON metrics below. Never invent data.
{json.dumps(snapshot, default=str, indent=2)}
"""
        llm_md, provider = _call_llm(prompt)

        if not llm_md:
            today_str = datetime.now(timezone.utc).strftime("%d %b %Y")
            lines = [f"# AirWatch Daily Environmental Briefing — {today_str}\n"]
            if leaderboard:
                worst = leaderboard[0]
                best = leaderboard[-1]
                lines.append("## 1. Executive Summary")
                lines.append(
                    f"- **Highest 30-day PM2.5:** {worst['city']} ({worst['avg_pm25']} µg/m³, "
                    f"NAQI {worst['avg_aqi']} · {worst['dominant_aqi_category']})."
                )
                lines.append(
                    f"- **Cleanest Monitored City:** {best['city']} ({best['avg_pm25']} µg/m³, "
                    f"NAQI {best['avg_aqi']} · {best['dominant_aqi_category']})."
                )
            if alerts:
                lines.append("\n## 2. Active Alerts & Sensor Health")
                for a in alerts[:5]:
                    lines.append(f"- **[{a['severity'].upper()}]** {a['title']} — {a['explanation']}")
            if forecasts:
                lines.append("\n## 3. 24-Hour ML Forecast Outlook")
                for f in forecasts[:6]:
                    lines.append(
                        f"- **{f['city']}:** {f['predicted_pm25']} µg/m³ "
                        f"({f['lower_ci_pm25']}–{f['upper_ci_pm25']}), "
                        f"{f['predicted_category']} · Risk: {f['risk_level']} ({f['model_name']})"
                    )
            if dq:
                lines.append("\n## 4. Pipeline & Data Quality Status")
                for c in dq:
                    lines.append(f"- `{c['check_name']}`: **{c['status'].upper()}** ({c['observed_value']})")
            llm_md = "\n".join(lines)

        report_id = str(uuid.uuid4())
        title = (
            f"Daily Briefing ({city}) — {datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
            if city
            else f"India Air Quality Intelligence Briefing — {datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
        )

        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO app.ai_reports
                        (report_id, report_type, city, title, summary_markdown, metrics_snapshot, provider)
                    VALUES (%s, 'daily_briefing', %s, %s, %s, %s::jsonb, %s)
                    """,
                    (report_id, city, title, llm_md, json.dumps(snapshot, default=str), provider),
                )
            conn.commit()

        tracker.add_metric("report_id", report_id)
        return {
            "report_id": report_id,
            "report_type": "daily_briefing",
            "city": city,
            "title": title,
            "summary_markdown": llm_md,
            "provider": provider,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
