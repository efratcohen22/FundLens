"""FundLens Assistant endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from ai.assistant import SUGGESTED, ask, is_live
from ai.guardrails.input_guard import MAX_QUESTION
from ai.models import AssistantAnswer, Plan
from backend.app.api.deps import Db
from backend.app.core.security import assistant_limit
from etl.config import settings

router = APIRouter(tags=["assistant"])


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=3, max_length=MAX_QUESTION)
    previous_plan: Plan | None = Field(
        default=None,
        description="Plan of the previous answer, for follow-ups. It is validated like a new plan.",
    )


class AssistantInfo(BaseModel):
    mode: Literal["live", "demo"]
    model: str | None
    suggested_questions: list[str]


@router.get("")
def get_info() -> AssistantInfo:
    """Which mode answers questions. Demo answers are rule-based and never come from Claude."""
    live = is_live()
    return AssistantInfo(
        mode="live" if live else "demo",
        model=settings.anthropic_model if live else None,
        suggested_questions=SUGGESTED,
    )


@router.post("/ask", dependencies=[Depends(assistant_limit)])
def post_question(body: Question, db: Db) -> AssistantAnswer:
    """Question to governed, validated answer. Unsupported questions return status not_supported."""
    return ask(db, body.question, body.previous_plan)
