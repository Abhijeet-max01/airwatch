"""Pydantic request & response schemas for AirWatch FastAPI."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AIQuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=600)


class NL2SQLRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class BriefingRequest(BaseModel):
    city: str | None = Field(default=None, max_length=64)
    period: str = Field(default="daily", pattern="^(daily|weekly)$")


class PipelineTriggerRequest(BaseModel):
    job: str = Field(
        pattern="^(dq-checks|predict-ml|briefing|ingest-weather|ingest-events)$"
    )
