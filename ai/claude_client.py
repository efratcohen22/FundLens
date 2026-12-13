"""The two Claude calls: plan the query, then explain the result.

Only the question, the metric catalog and aggregated result rows leave the
machine. Donor codes, messages and single transactions are never sent.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, TypeVar

import anthropic
from pydantic import BaseModel

from ai.models import Explanation, Plan
from etl.config import settings
from semantic.catalog import load_catalog
from semantic.engine import DIMENSIONS

PROMPTS = Path(__file__).parent / "prompts"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
T = TypeVar("T", bound=BaseModel)


class AssistantUnavailable(RuntimeError):
    """The model could not be used. The message is safe to show."""


class ClaudeClient:
    def __init__(self, filters: dict[str, list[str]], client: Any = None) -> None:
        # The key is passed explicitly: live mode must only ever start from this project's .env.
        self.client = client or anthropic.Anthropic(
            api_key=settings.anthropic_api_key, timeout=45.0, max_retries=1
        )
        self.model = settings.anthropic_model
        self.filters = filters
        self.usage: dict[str, int] = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cache_read": 0}

    def _ask(self, system: str, content: str, schema: type[T], effort: Literal["low", "medium", "high"]) -> T:
        try:
            response = self.client.beta.messages.parse(
                model=self.model,
                max_tokens=8000,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": content}],
                output_format=schema,
                output_config={"effort": effort},
                fallbacks="default",
                betas=[FALLBACK_BETA],
            )
        except anthropic.AuthenticationError as error:
            raise AssistantUnavailable("The Claude API key was rejected. Check ANTHROPIC_API_KEY.") from error
        except anthropic.RateLimitError as error:
            raise AssistantUnavailable("The Claude API is rate limited. Try again in a minute.") from error
        except anthropic.APIStatusError as error:
            raise AssistantUnavailable(f"The Claude API returned an error ({error.status_code}).") from error
        except anthropic.APIConnectionError as error:
            raise AssistantUnavailable("The Claude API could not be reached.") from error
        self.usage["calls"] += 1
        self.usage["input_tokens"] += response.usage.input_tokens
        self.usage["output_tokens"] += response.usage.output_tokens
        self.usage["cache_read"] += response.usage.cache_read_input_tokens or 0
        if response.stop_reason == "refusal":
            raise AssistantUnavailable("The model declined this question.")
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            raise AssistantUnavailable("The model did not return a complete answer.")
        return response.parsed_output

    def plan(self, question: str, previous: Plan | None) -> Plan:
        content = f"<question>{question}</question>"
        if previous:
            content += f"\n<previous_plan>{previous.model_dump_json(exclude_none=True)}</previous_plan>"
        return self._ask(planner_prompt(json.dumps(self.filters)), content, Plan, "low")

    def explain(self, payload: dict[str, Any]) -> Explanation:
        content = json.dumps(payload, ensure_ascii=False, default=str)
        return self._ask((PROMPTS / "explainer.md").read_text("utf-8"), content, Explanation, "low")


@lru_cache
def planner_prompt(filters: str) -> str:
    catalog = "\n".join(
        f"{m.id} | {m.name} | {m.status} | {m.view or '-'} | {m.definition} | {m.reason or m.limitations}"
        for m in load_catalog().values()
    )
    dimensions = "\n".join(f"- {view}: {', '.join(names)}" for view, names in DIMENSIONS.items())
    return (
        (PROMPTS / "planner.md")
        .read_text("utf-8")
        .replace("{dimensions}", dimensions)
        .replace("{filters}", filters)
        .replace("{catalog}", catalog)
    )
