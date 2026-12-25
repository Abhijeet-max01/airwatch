"""AI Assistant, guardrailed NL-to-SQL Data Explorer, and AI Reports endpoints."""

from __future__ import annotations

from typing import Any

from airwatch.ai.assistant import answer_environmental_question, natural_language_to_sql_answer
from airwatch.ai.reports import generate_daily_briefing
from airwatch.db import fetch_all
from fastapi import APIRouter, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.schemas.models import AIQuestionRequest, BriefingRequest, NL2SQLRequest

router = APIRouter(prefix="/api/v1/ai", tags=["artificial-intelligence"])
limiter = Limiter(key_func=get_remote_address)


@router.post("/ask")
@limiter.limit("20/minute")
def ask_assistant(request: Request, body: AIQuestionRequest) -> dict[str, Any]:
    """Answer environmental questions grounded in live Postgres Gold/ML/Ops data + RAG."""
    return answer_environmental_question(body.question)


@router.post("/nl2sql")
@limiter.limit("15/minute")
def run_nl2sql(request: Request, body: NL2SQLRequest) -> dict[str, Any]:
    """Translate natural language into AST-validated read-only SQL and return live results."""
    return natural_language_to_sql_answer(body.question)


@router.post("/reports/generate")
@limiter.limit("10/minute")
def create_briefing(request: Request, body: BriefingRequest) -> dict[str, Any]:
    """Generate and persist a grounded daily or weekly environmental intelligence briefing."""
    return generate_daily_briefing(city=body.city, period=body.period)


@router.get("/reports")
def list_reports() -> dict[str, Any]:
    """List previously generated AI briefings from `app.ai_reports`."""
    rows = fetch_all(
        """
        SELECT report_id, report_type, city, title, summary_markdown, metrics_snapshot, provider, created_at
        FROM app.ai_reports
        ORDER BY created_at DESC
        LIMIT 20
        """
    )
    return {"reports": rows}
