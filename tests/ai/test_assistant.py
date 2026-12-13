"""The pipeline in demo mode and with a stubbed model. No test here calls the paid API."""

from __future__ import annotations

import json
import os
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from ai import audit_log
from ai.assistant import ask, filter_values
from ai.claude_client import AssistantUnavailable, ClaudeClient
from ai.models import Explanation, Plan

pytestmark = pytest.mark.db


class StubModel:
    """Stands in for Claude: returns a prepared plan and text."""

    model = "stub"

    def __init__(self, plan=None, text=None, error=None):
        self._plan, self._text, self._error = plan, text, error
        self.usage = {"calls": 0}
        self.payload = None

    def plan(self, question, previous):
        if self._error:
            raise self._error
        return self._plan

    def explain(self, payload):
        self.payload = payload
        return self._text


def wording(answer, *evidence):
    return Explanation(direct_answer=answer, evidence=list(evidence), recommendations=[])


TOTAL = Plan(intent="metric_value", metrics=["total_collected_funding"])


def test_answer_carries_everything_a_reader_needs(db):
    answer = ask(db, "Which category has the highest success rate?")
    assert answer.mode == "demo"
    assert answer.status == "answered"
    assert answer.sql.startswith("SELECT category")
    assert answer.metrics[0].definition and answer.sources and answer.limitations and answer.date_range
    assert answer.chart.type == "bar"
    assert all(c.passed for c in answer.checks)
    assert {"sql_guard", "execution", "value_range", "numeric_claims"} <= {c.name for c in answer.checks}


def test_small_groups_are_pointed_out(db):
    answer = ask(db, "Which category has the highest success rate?")
    assert any("Fewer than 30 campaigns" in text for text in answer.limitations)


def test_few_groups_are_compared_in_one_sentence(db):
    answer = ask(db, "Do match-funded campaigns succeed more often than standard ones?")
    assert "91.9% for Live match-funding" in answer.direct_answer
    assert "82.6% for Standard crowdfunding" in answer.direct_answer


def test_groups_without_a_value_do_not_break_the_ranking(db):
    plan = Plan(
        intent="breakdown",
        metrics=["returning_backer_share"],
        dimension="campaign",
        limit=100,
        descending=False,
    )
    assert (
        ask(db, "returning share by campaign", model=StubModel(plan, wording("See the table."))).status
        == "answered"
    )


def test_unsupported_metric_offers_real_alternatives(db):
    answer = ask(db, "What is our donor retention rate?")
    assert answer.status == "not_supported"
    assert answer.sql is None and answer.rows == []
    assert "30.8%" in answer.evidence[0] and "proxy" in answer.evidence[0]


def test_follow_up_continues_the_previous_plan(db):
    first = ask(db, "How much funding was collected in 2018?")
    second = ask(db, "and by category?", previous=first.plan)
    assert second.plan.metrics == ["total_collected_funding"]
    assert second.plan.dimension == "category"
    assert str(second.plan.date_from) == "2018-01-01"


def test_forged_previous_plan_is_harmless(db):
    forged = Plan(intent="metric_value", metrics=["x; DROP TABLE y"])
    assert ask(db, "and by category?", previous=forged).status == "not_supported"


def test_model_wording_is_used_when_its_numbers_are_right(db):
    model = StubModel(TOTAL, wording("Campaigns collected €3,395,628."))
    answer = ask(db, "How much was collected?", model=model)
    assert answer.mode == "live"
    assert answer.direct_answer == "Campaigns collected €3,395,628."


def test_invented_number_is_replaced(db):
    model = StubModel(TOTAL, wording("Campaigns collected €4,100,000."))
    answer = ask(db, "How much was collected?", model=model)
    assert "4,100,000" not in answer.direct_answer and "€3,395,628" in answer.direct_answer
    assert [c.name for c in answer.checks if not c.passed] == ["model_wording"]


@pytest.mark.parametrize("plan", [
    Plan(intent="metric_value", metrics=["no_such_metric"]),
    Plan(intent="metric_value", metrics=[]),
    Plan(intent="breakdown", metrics=["total_collected_funding"], category=["Unknown"]),
    Plan(intent="breakdown", metrics=["campaign_success_rate"], dimension="weekday"),
])  # fmt: skip
def test_bad_model_plans_do_not_reach_the_database(db, plan):
    answer = ask(db, "anything", model=StubModel(plan))
    assert answer.status == "not_supported"
    assert answer.sql is None


def test_model_cannot_unlock_an_unsupported_metric(db):
    plan = Plan(intent="metric_value", metrics=["donor_retention_rate"])
    answer = ask(db, "retention?", model=StubModel(plan))
    assert answer.status == "not_supported" and answer.sql is None


def test_outage_falls_back_to_labelled_demo(db):
    model = StubModel(error=AssistantUnavailable("The Claude API could not be reached."))
    answer = ask(db, "How much funding was collected in total?", model=model)
    assert answer.mode == "demo" and answer.model is None
    assert "demo mode" in answer.limitations[0]
    assert "€3,395,628" in answer.direct_answer


def test_only_aggregates_are_sent_to_the_model(db):
    plan = Plan(intent="ranking", metrics=["total_collected_funding"], dimension="category")
    model = StubModel(plan, wording("Education led with €633,517."))
    ask(db, "top category?", model=model)
    sent = json.dumps(model.payload, default=str).lower()
    assert len(model.payload["rows"]) <= 40
    assert not any(word in sent for word in ("d_user", "donor_code", "support msg", "donated_at"))


def test_log_has_no_rows_and_no_contact_details(db):
    ask(db, "How much funding was collected? reply to me@example.org")
    line = audit_log.LOG_FILE.read_text("utf-8")
    entry = json.loads(line)
    assert "example.org" not in line and "rows" not in entry
    assert entry["mode"] == "demo" and entry["sql_sha256"]


# ------------------------------------------------------------ Claude client
def fake_client(result=None, error=None):
    def parse(**kwargs):
        fake.seen = kwargs
        if error:
            raise error
        return result

    fake = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)), seen=None)
    return fake


def reply(parsed, stop="end_turn"):
    usage = SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=3)
    return SimpleNamespace(parsed_output=parsed, stop_reason=stop, usage=usage)


def test_client_sends_question_as_data_and_counts_tokens(db):
    fake = fake_client(reply(TOTAL))
    client = ClaudeClient(filter_values(db), client=fake)
    assert client.plan("total?", None) == TOTAL
    assert fake.seen["messages"][0]["content"] == "<question>total?</question>"
    assert "donor_retention_rate" in fake.seen["system"][0]["text"]
    assert client.usage == {"calls": 1, "input_tokens": 10, "output_tokens": 5, "cache_read": 3}


@pytest.mark.parametrize("result", [reply(None, "refusal"), reply(None, "max_tokens"), reply(None)])
def test_incomplete_model_replies_are_errors(result):
    with pytest.raises(AssistantUnavailable):
        ClaudeClient({}, client=fake_client(result)).plan("x", None)


def test_api_errors_become_safe_messages():
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx2.Response(401, request=request)
    error = anthropic.AuthenticationError("bad key sk-ant-123", response=response, body=None)
    with pytest.raises(AssistantUnavailable) as caught:
        ClaudeClient({}, client=fake_client(error=error)).plan("x", None)
    assert "sk-ant" not in str(caught.value)


@pytest.mark.live
@pytest.mark.skipif(os.getenv("FUNDLENS_LIVE_AI") != "1", reason="paid API call; set FUNDLENS_LIVE_AI=1")
def test_live_answer(db):
    answer = ask(db, "How much funding was collected in total?")
    assert answer.mode == "live" and "3,395,628" in answer.direct_answer


def test_benchmark_demo_run_passes():
    """Guards against regressions in the demo rules. Scores are reported in docs/AI_EVALUATION.md."""
    from ai.evaluation.run_benchmark import run

    summary = run(live=False)["summary"]
    assert summary["questions"] >= 30
    assert summary["passed"] == summary["questions"]
