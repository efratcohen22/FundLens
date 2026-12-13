"""Typed contract between the planner, the pipeline and the API."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal[
    "metric_value", "breakdown", "trend", "ranking", "definition", "data_quality", "unsupported", "out_of_scope",
]  # fmt: skip
Dimension = Literal[
    "month", "quarter", "year", "weekday", "funding_type", "category", "legal_type", "language",
    "gift_band", "donation_status", "campaign", "sdg",
]  # fmt: skip


class Plan(BaseModel):
    """What to compute. There is no SQL here: the semantic engine writes it."""

    model_config = ConfigDict(extra="forbid")

    intent: Intent
    metrics: list[str] = Field(default=[], description="Metric ids from the catalog, main one first")
    dimension: Dimension | None = None
    date_from: date | None = None
    date_to: date | None = None
    funding_type: list[str] = []
    category: list[str] = []
    descending: bool = True
    limit: int = 20
    reason: str | None = Field(
        default=None, description="One sentence for the user when the question cannot be answered"
    )


class Explanation(BaseModel):
    """Text written by the model from query results. Numbers are checked afterwards."""

    model_config = ConfigDict(extra="forbid")

    direct_answer: str
    evidence: list[str]
    recommendations: list[str]


class Check(BaseModel):
    name: str
    passed: bool
    detail: str


class MetricNote(BaseModel):
    id: str
    name: str
    status: str
    unit: str
    definition: str
    limitations: str


class Chart(BaseModel):
    type: Literal["bar", "line", "stat"]
    x: str | None = None
    y: list[str]


class AssistantAnswer(BaseModel):
    mode: Literal["live", "demo"] = Field(description="demo answers are rule-based, not from Claude")
    question: str
    status: Literal["answered", "not_supported", "refused", "failed"]
    direct_answer: str
    evidence: list[str] = []
    date_range: str | None = None
    metrics: list[MetricNote] = []
    sources: list[str] = []
    sql: str | None = None
    sql_parameters: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    chart: Chart | None = None
    limitations: list[str] = []
    recommendations: list[str] = []
    checks: list[Check] = []
    suggested_questions: list[str] = []
    plan: Plan | None = None
    latency_ms: int = 0
    model: str | None = None
