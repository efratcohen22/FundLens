"""FundLens Assistant.

question -> screen -> plan -> governed SQL -> guard -> execute -> check -> explain -> check numbers

Live mode uses Claude for the plan and the wording. Demo mode uses keyword rules
and templates, and says so. Everything between those two steps is the same code.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

from ai import demo_planner
from ai.audit_log import write_log
from ai.claude_client import AssistantUnavailable, ClaudeClient
from ai.guardrails.input_guard import MAX_QUESTION, screen
from ai.guardrails.numbers import unsupported_numbers
from ai.guardrails.sql_guard import UnsafeSql, check_sql
from ai.models import AssistantAnswer, Chart, Check, Explanation, MetricNote, Plan
from etl.config import rules, settings
from semantic.catalog import Metric, load_catalog
from semantic.engine import TIME_DIMENSIONS, Filters, SemanticError, compile_query, format_value

log = logging.getLogger("fundlens.assistant")
SOURCE = "Goteo.org dataset, Harvard Dataverse doi:10.7910/DVN/KTIX3D v3.0 (CC0)"
ROW_LIMIT = 100
TIMEOUT_MS = 5000
SMALL_GROUP = 30
# Ratios that may legitimately leave the 0-100% range.
UNBOUNDED = {"funding_growth_rate", "campaign_goal_achievement"}
SUGGESTED = [
    "How much funding was collected in total?",
    "Which month was the strongest for funding?",
    "Do match-funded campaigns succeed more often than standard ones?",
    "What share of funding came from institutional matching?",
    "Which categories have the highest success rate?",
    "How concentrated are gifts among the largest 10%?",
    "What is our donor retention rate?",
    "How is campaign goal achievement calculated?",
]


class Model(Protocol):
    """What the pipeline needs from a language model. Tests pass a stub."""

    model: str
    usage: dict[str, int]

    def plan(self, question: str, previous: Plan | None) -> Plan: ...

    def explain(self, payload: dict[str, Any]) -> Explanation: ...


@dataclass
class Result:
    metrics: list[Metric]
    rows: list[dict[str, Any]]
    sql: str
    params: dict[str, Any]
    checks: list[Check]
    facts: dict[str, str] = field(default_factory=dict)
    fact_values: list[Any] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    date_range: str = ""


def is_live() -> bool:
    return bool(settings.anthropic_api_key)


def ask(
    db: Connection, question: str, previous: Plan | None = None, model: Model | None = None
) -> AssistantAnswer:
    """Answer one question. Never raises for a bad question or an unavailable model."""
    started = time.perf_counter()
    question = " ".join(question.split())[:MAX_QUESTION]
    usage: dict[str, int] = {}
    notice = None
    if model is None and is_live():
        model = ClaudeClient(filter_values(db))
    try:
        answer = _answer(db, question, previous, model)
    except AssistantUnavailable as error:
        notice = f"{error} This answer was produced by the rule-based demo mode instead."
        answer = _answer(db, question, previous, None)
    if notice:
        answer.limitations.insert(0, notice)
    if model:
        usage = model.usage
        answer.model = model.model if answer.mode == "live" else None
    answer.latency_ms = round((time.perf_counter() - started) * 1000)
    if not answer.suggested_questions:
        answer.suggested_questions = [q for q in SUGGESTED if q != question][:3]
    try:
        write_log(answer, usage)
    except OSError:
        log.warning("assistant log could not be written")
    return answer


def filter_values(db: Connection) -> dict[str, list[str]]:
    row = db.execute(text(
        "SELECT array_agg(DISTINCT funding_type ORDER BY funding_type), "
        "array_agg(DISTINCT category ORDER BY category) FROM analytics.v_campaigns"
    )).one()  # fmt: skip
    return {"funding_type": row[0], "category": row[1]}


def _answer(db: Connection, question: str, previous: Plan | None, model: Model | None) -> AssistantAnswer:
    mode = "live" if model else "demo"
    blocked = screen(question)
    if blocked:
        return AssistantAnswer(
            mode=mode, question=question, status="refused", direct_answer=blocked[1],
            checks=[Check(name="question_screen", passed=False, detail=blocked[0])],
        )  # fmt: skip
    plan = model.plan(question, previous) if model else demo_planner.make_plan(question, previous)
    answer = AssistantAnswer(mode=mode, question=question, status="answered", direct_answer="", plan=plan)

    if plan.intent == "out_of_scope":
        answer.status = "not_supported"
        answer.direct_answer = plan.reason or "This question is outside the Goteo dataset."
        return answer
    if plan.intent == "data_quality":
        return _data_quality(db, answer)
    try:
        metrics = _known_metrics(plan)
        if plan.intent == "definition":
            return _definition(answer, metrics[0])
        if plan.intent == "unsupported" or metrics[0].status == "unsupported":
            return _unsupported(db, answer, metrics)
        result = _compute(db, plan, metrics)
    except (SemanticError, UnsafeSql) as error:
        answer.status = "not_supported"
        answer.direct_answer = str(error)
        answer.checks.append(Check(name="governed_plan", passed=False, detail=str(error)))
        return answer
    except DBAPIError as error:
        log.error("assistant query failed", extra={"fields": {"kind": type(error.orig).__name__}})
        answer.status = "failed"
        answer.direct_answer = "The query did not finish. Try a narrower question."
        answer.checks.append(Check(name="execution", passed=False, detail="query failed or timed out"))
        return answer

    answer.metrics = [_note(m) for m in result.metrics]
    answer.rows, answer.sql = result.rows, result.sql
    answer.sql_parameters = {k: str(v) if isinstance(v, date) else v for k, v in result.params.items()}
    answer.date_range, answer.checks = result.date_range, result.checks
    answer.limitations = result.limitations
    answer.sources = [SOURCE, f"Database view analytics.{result.metrics[0].view}"]
    answer.chart = _chart(plan, result)
    if not result.rows or result.rows[0].get(result.metrics[0].id) is None:
        answer.status = "not_supported"
        answer.direct_answer = "No data matches these filters, so there is nothing to report."
        return answer

    template = _explain(plan, result)
    written = template
    if model:
        written = model.explain({
            "question": question, "date_range": result.date_range, "plan": plan.model_dump(mode="json"),
            "metrics": [n.model_dump() for n in answer.metrics],
            "facts": result.facts, "rows": result.rows[:40], "limitations": result.limitations,
        })  # fmt: skip
    context = " ".join([
        question, result.date_range, *(m.definition + m.name for m in result.metrics), *result.limitations,
    ])  # fmt: skip
    body = " ".join([written.direct_answer, *written.evidence, *written.recommendations])
    wrong = unsupported_numbers(body, _all_values(result), context)
    if wrong and model:
        answer.limitations.append(
            "The model's wording contained a number that is not in the data, so it was replaced by a template."
        )
        answer.checks.append(
            Check(name="model_wording", passed=False, detail=f"rejected: {', '.join(wrong)}")
        )
        written, wrong = template, []
    answer.checks.append(Check(
        name="numeric_claims", passed=not wrong,
        detail="every number in the answer appears in the result" if not wrong else f"not found: {', '.join(wrong)}",
    ))  # fmt: skip
    answer.direct_answer, answer.evidence = written.direct_answer, written.evidence
    answer.recommendations = written.recommendations
    return answer


def _known_metrics(plan: Plan) -> list[Metric]:
    catalog = load_catalog()
    unknown = [m for m in plan.metrics if m not in catalog]
    if unknown:
        raise SemanticError(f"Unknown metric: {', '.join(unknown)}")
    if not plan.metrics:
        raise SemanticError(plan.reason or "The question does not name a metric FundLens governs.")
    return [catalog[m] for m in dict.fromkeys(plan.metrics)][:4]


def _compute(db: Connection, plan: Plan, metrics: list[Metric]) -> Result:
    known = filter_values(db)
    for name in ("funding_type", "category"):
        unknown = set(getattr(plan, name)) - set(known[name])
        if unknown:
            raise SemanticError(f"Unknown {name.replace('_', ' ')}: {', '.join(sorted(unknown))}")
    filters = Filters(
        plan.date_from, plan.date_to, tuple(sorted(plan.funding_type)), tuple(sorted(plan.category))
    )
    main = metrics[0]
    ids = [m.id for m in metrics if (m.view, m.base, m.ignores_date_filter) == (main.view, main.base, main.ignores_date_filter)]  # fmt: skip
    # Show the group size next to campaign ratios, so small groups are visible.
    if plan.dimension and main.view == "v_campaigns" and "campaigns_launched" not in ids:
        ids.append("campaigns_launched")
    metrics = [load_catalog()[i] for i in ids]
    is_series = plan.dimension in TIME_DIMENSIONS and plan.intent != "ranking"
    query = compile_query(
        ids, plan.dimension, filters, order_by=None if is_series or not plan.dimension else main.id,
        descending=plan.descending, limit=max(1, min(plan.limit, ROW_LIMIT)),
    )  # fmt: skip
    check_sql(query.sql)
    checks = [
        Check(name="sql_guard", passed=True, detail="one read-only SELECT on an allowed view, values bound")
    ]

    db.execute(text(f"SET LOCAL statement_timeout = {TIMEOUT_MS}"))
    rows = [dict(r) for r in db.execute(text(query.sql), query.params).mappings()]
    rows = [{k: _plain(v) for k, v in r.items()} for r in rows]
    if plan.dimension:
        rows = [r for r in rows if r[main.id] is not None]
    checks.append(Check(name="execution", passed=bool(rows), detail=f"{len(rows)} row(s) returned"))
    result = Result(metrics, rows, query.sql, query.params, checks)
    _check_values(db, plan, filters, main, result)
    _describe_period(db, plan, main, result)
    return result


def _check_values(db: Connection, plan: Plan, filters: Filters, main: Metric, result: Result) -> None:
    for metric in result.metrics:
        if metric.unit == "percent" and metric.id not in UNBOUNDED:
            values = [r[metric.id] for r in result.rows if r[metric.id] is not None]
            good = all(0 <= v <= 1 for v in values)
            result.checks.append(
                Check(name="value_range", passed=good, detail=f"{metric.name} lies between 0% and 100%")
            )
    additive = main.unit in ("eur", "count") and plan.dimension and plan.dimension != "sdg"
    total = None
    if additive:
        query = compile_query([main.id], None, filters)
        total = _plain(db.execute(text(query.sql), query.params).scalar())
        shown = sum(r[main.id] or 0 for r in result.rows)
        complete = len(result.rows) < result.params["row_limit"]
        if complete:
            result.checks.append(Check(
                name="parts_match_total", passed=abs(shown - (total or 0)) < 0.01,
                detail=f"rows add up to {format_value(total, main.unit)}",
            ))  # fmt: skip
    _collect_facts(plan, main, result, total)


def _ranked(rows: list[dict[str, Any]], main: Metric) -> list[dict[str, Any]]:
    """Highest first. A group without a value (no denominator) cannot be ranked."""
    return sorted((r for r in rows if r[main.id] is not None), key=lambda r: r[main.id], reverse=True)


def _collect_facts(plan: Plan, main: Metric, result: Result, total: float | None) -> None:
    """Pre-calculated figures, so neither a template nor the model has to do arithmetic."""
    rows, facts = result.rows, result.facts

    def add(label: str, value: Any, unit: str) -> None:
        facts[label] = format_value(value, unit)
        result.fact_values.append(value)

    if not rows or rows[0][main.id] is None:
        return
    if not plan.dimension:
        for metric in result.metrics:
            add(metric.name, rows[0][metric.id], metric.unit)
        return
    ranked = _ranked(rows, main)
    high, low = ranked[0], ranked[-1]
    add(f"highest: {_label(high[plan.dimension], plan.dimension)}", high[main.id], main.unit)
    add(f"lowest: {_label(low[plan.dimension], plan.dimension)}", low[main.id], main.unit)
    if total:
        add("total", total, main.unit)
        add("share of the highest in the total", high[main.id] / total, "percent")
        if plan.intent == "ranking" and len(rows) > 1:
            add(
                f"share of the {len(rows)} rows shown in the total",
                sum(r[main.id] for r in ranked) / total,
                "percent",
            )
    if main.unit == "percent" and len(rows) > 1:
        points = (high[main.id] - low[main.id]) * 100
        facts["difference highest to lowest"] = f"{points:.1f} percentage points"
        result.fact_values.append(points)
    result.fact_values.append(len(rows))


def _describe_period(db: Connection, plan: Plan, main: Metric, result: Result) -> None:
    window = rules()["stable_window"]
    start, end = date.fromisoformat(str(window["start"])), date.fromisoformat(str(window["end"]))
    if main.ignores_date_filter:
        result.date_range = "May 2018 to February 2019 against May 2017 to February 2018"
        if plan.date_from:
            result.limitations.append(
                "This metric compares two fixed periods, so the requested dates were not applied."
            )
    else:
        column = "donation_date" if main.view == "v_donations" else "published_date"
        first, last = db.execute(
            text(f"SELECT MIN({column}), MAX({column}) FROM analytics.{main.view}")
        ).one()
        low, high = max(plan.date_from or first, first), min(plan.date_to or last, last)
        basis = "gift date" if main.view == "v_donations" else "campaign launch date"
        result.date_range = f"{_day(low)} to {_day(high)}, by {basis}"
        if plan.dimension in TIME_DIMENSIONS and (low < start or high > end):
            result.limitations.append(
                "Only May 2017 to February 2019 has complete campaign coverage. Earlier and later periods look smaller than they were."
            )
    for metric in result.metrics:
        if metric.id != "campaigns_launched" or len(result.metrics) == 1:
            prefix = "Proxy metric. " if metric.status == "proxy" else ""
            result.limitations.append(f"{metric.name}: {prefix}{metric.limitations}")
    has_group_size = bool(result.rows) and "campaigns_launched" in result.rows[0]
    if main.unit in ("percent", "number") and plan.dimension and has_group_size:
        small = [r for r in result.rows if (r.get("campaigns_launched") or 0) < SMALL_GROUP]
        if small:
            names = ", ".join(_label(r[plan.dimension], plan.dimension) for r in small[:4])
            result.limitations.append(
                f"Fewer than {SMALL_GROUP} campaigns in: {names}. Small groups move a lot by chance."
            )
    if plan.dimension == "funding_type":
        result.limitations.append(
            "Institutions chose which projects to match, so differences between funding types are associations, not effects."
        )


def _explain(plan: Plan, result: Result) -> Explanation:
    """Template wording. Used in demo mode and when the model's wording fails the number check."""
    main, rows = result.metrics[0], result.rows
    name = main.name
    scope = [*plan.category, *plan.funding_type]
    where = f" for {' and '.join(scope)}" if scope else ""
    if not plan.dimension:
        value = format_value(rows[0][main.id], main.unit)
        evidence = [f"Definition: {main.definition}"]
        evidence += [f"{m.name}: {format_value(rows[0][m.id], m.unit)}" for m in result.metrics[1:]]
        return Explanation(direct_answer=f"{name}{where} was {value}.", evidence=evidence, recommendations=[])

    dim = plan.dimension
    ranked = _ranked(rows, main)
    high, low = ranked[0], ranked[-1]
    top = rows[0] if plan.intent == "ranking" else high
    word = "lowest" if plan.intent == "ranking" and not plan.descending else "highest"
    answer = f"{_label(top[dim], dim)} had the {word} {name.lower()}{where}: {format_value(top[main.id], main.unit)}."
    if plan.intent == "breakdown" and 2 <= len(ranked) <= 4:
        # With a handful of groups the comparison itself is the answer.
        parts = [f"{format_value(r[main.id], main.unit)} for {_label(r[dim], dim)}" for r in ranked]
        answer = f"{name}{where} was {', '.join(parts[:-1])} and {parts[-1]}."
    evidence = []
    if plan.intent == "ranking":
        following = [f"{_label(r[dim], dim)} ({format_value(r[main.id], main.unit)})" for r in rows[1:4]]
        if following:
            evidence.append(f"Next: {', '.join(following)}.")
    elif len(rows) > 1:
        evidence.append(f"Lowest: {_label(low[dim], dim)} with {format_value(low[main.id], main.unit)}.")
    for label in ("total", "difference highest to lowest"):
        if label in result.facts:
            evidence.append(f"{label.capitalize()}: {result.facts[label]}.")
    if "campaigns_launched" in top and main.id != "campaigns_launched":
        count = top["campaigns_launched"]
        evidence.append(f"{_label(top[dim], dim)} covers {count:,} campaign{'s' if count != 1 else ''}.")
        large = [r for r in rows if r["campaigns_launched"] >= SMALL_GROUP]
        if count < SMALL_GROUP and large:
            evidence.append(
                f"With at least {SMALL_GROUP} campaigns: {_label(large[0][dim], dim)} "
                f"({format_value(large[0][main.id], main.unit)})."
            )
    return Explanation(direct_answer=answer, evidence=evidence, recommendations=_recommend(plan, main))


def _recommend(plan: Plan, main: Metric) -> list[str]:
    """Only where the analysis in docs/ANALYSIS_FINDINGS.md backs the advice."""
    if plan.dimension == "month" and main.id == "total_collected_funding":
        return [
            "Plan launches around the spring and autumn peaks and avoid August, then check the result against the same month a year earlier."
        ]
    if plan.dimension == "gift_band":
        return ["Track large gifts separately: a small group of gifts brings a large part of the money."]
    if plan.dimension == "funding_type" and main.id == "campaign_success_rate":
        return [
            "Before crediting matching, compare matched and unmatched campaigns of similar goal and category."
        ]
    return []


def _definition(answer: AssistantAnswer, metric: Metric) -> AssistantAnswer:
    answer.metrics = [_note(metric)]
    answer.sources = ["Metric catalog, semantic/metrics/metrics.yaml"]
    answer.direct_answer = f"{metric.name}: {metric.definition}"
    answer.evidence = [
        f"Formula: {metric.formula}",
        f"Filters: {metric.filters}",
        f"Exclusions: {metric.exclusions}",
    ]
    answer.limitations = [metric.reason or metric.limitations]
    answer.checks = [Check(name="governed_definition", passed=True, detail="read from the metric catalog")]
    return answer


def _unsupported(db: Connection, answer: AssistantAnswer, metrics: list[Metric]) -> AssistantAnswer:
    """Say why, and offer the closest governed metrics with their real values."""
    blocked = next((m for m in metrics if m.status == "unsupported"), None)
    answer.status = "not_supported"
    reason = (blocked.reason if blocked else None) or (answer.plan.reason if answer.plan else None)
    answer.direct_answer = reason or "The data cannot answer this question."
    if blocked:
        answer.direct_answer = f"{blocked.name} is not available. {reason}"
        answer.metrics = [_note(blocked)]
        catalog = load_catalog()
        for metric_id in blocked.alternatives:
            metric = catalog[metric_id]
            query = compile_query([metric_id])
            check_sql(query.sql)
            value = db.execute(text(query.sql), query.params).scalar()
            label = "proxy" if metric.status == "proxy" else "supported"
            answer.evidence.append(
                f"Closest available ({label}): {metric.name} is {format_value(value, metric.unit)}. {metric.definition}"
            )
            answer.metrics.append(_note(metric))
        answer.sources = [SOURCE]
    answer.checks = [
        Check(name="evidence_status", passed=True, detail="unsupported metric was not estimated")
    ]
    return answer


QUALITY_SQL = """SELECT r.started_at::date AS loaded_on, r.rows_extracted, r.rows_loaded, r.rows_quarantined,
       (SELECT COUNT(*) FROM analytics.v_reconciliation)              AS checks_total,
       (SELECT COUNT(*) FROM analytics.v_reconciliation WHERE passed) AS checks_passed,
       (SELECT COUNT(*) FROM analytics.v_data_quality_issues)         AS open_findings
FROM analytics.v_etl_runs r WHERE r.status = 'success' ORDER BY r.run_id DESC LIMIT 1"""


def _data_quality(db: Connection, answer: AssistantAnswer) -> AssistantAnswer:
    """A fixed query: monitoring questions do not need a plan."""
    row = db.execute(text(QUALITY_SQL)).mappings().first()
    if not row:
        answer.status, answer.direct_answer = "failed", "No successful load has been recorded yet."
        return answer
    answer.rows, answer.sql = [{k: _plain(v) for k, v in row.items()}], QUALITY_SQL
    answer.direct_answer = (
        f"The last load on {_day(row['loaded_on'])} passed {row['checks_passed']} of {row['checks_total']} "
        f"reconciliation checks and loaded {row['rows_loaded']:,} of {row['rows_extracted']:,} donation rows."
    )
    answer.evidence = [
        f"{row['rows_quarantined']:,} rows were quarantined because their project is missing from the campaign table.",
        f"{row['open_findings']} data quality findings are documented on the Data Quality Monitor page.",
    ]
    answer.sources = [SOURCE, "Database views analytics.v_etl_runs and analytics.v_reconciliation"]
    answer.limitations = [
        "The published donor code does not identify people, so donor-level metrics are blocked."
    ]
    answer.checks = [
        Check(name="fixed_query", passed=True, detail="reviewed monitoring query, no user input")
    ]
    return answer


def _chart(plan: Plan, result: Result) -> Chart:
    if not plan.dimension:
        return Chart(type="stat", y=[result.metrics[0].id])
    kind = "line" if plan.dimension in TIME_DIMENSIONS and plan.intent != "ranking" else "bar"
    return Chart(type=kind, x=plan.dimension, y=[result.metrics[0].id])


def _note(metric: Metric) -> MetricNote:
    return MetricNote(
        id=metric.id, name=metric.name, status=metric.status, unit=metric.unit,
        definition=metric.definition, limitations=metric.reason or metric.limitations,
    )  # fmt: skip


def _all_values(result: Result) -> list[Any]:
    """Everything a sentence may quote, including the small-group threshold."""
    cells = [v for row in result.rows for v in row.values()]
    return [SMALL_GROUP, *result.fact_values, *cells, *result.facts.values(), *result.facts]


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    return value.isoformat() if isinstance(value, date) else value


def _day(value: date) -> str:
    return f"{value.day} {value:%B %Y}"


def _label(value: Any, dimension: str) -> str:
    if dimension in ("month", "quarter") and value:
        day = date.fromisoformat(str(value))
        return f"{day:%B %Y}" if dimension == "month" else f"Q{(day.month + 2) // 3} {day.year}"
    return str(value)
