"""Turn metric names, one dimension and filters into parameterised SQL.

The API, the assistant and the reconciliation tests all call this module, so a
metric has exactly one SQL implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import Connection, text

from semantic.catalog import Metric, load_catalog

# dimension -> column, per view. Anything not listed here cannot be requested.
DIMENSIONS: dict[str, dict[str, str]] = {
    "v_donations": {
        "month": "donation_month",
        "year": "donation_year",
        "weekday": "donation_weekday",
        "funding_type": "funding_type",
        "category": "category",
        "legal_type": "legal_type",
        "language": "language",
        "gift_band": "gift_band",
        "donation_status": "donation_status",
        "campaign": "campaign_name",
    },
    "v_campaigns": {
        "month": "published_month",
        "quarter": "published_quarter",
        "funding_type": "funding_type",
        "category": "category",
        "legal_type": "legal_type",
        "language": "language",
        "campaign": "campaign_name",
        "sdg": "sdg",
    },
}
DATE_COLUMN = {"v_donations": "donation_date", "v_campaigns": "published_date"}
TIME_DIMENSIONS = {"month", "quarter", "year"}


class SemanticError(ValueError):
    """The request cannot be answered by the semantic layer."""


@dataclass(frozen=True)
class Filters:
    date_from: date | None = None
    date_to: date | None = None
    funding_type: tuple[str, ...] = ()
    category: tuple[str, ...] = ()
    campaign_key: int | None = None

    def describe(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v not in (None, ())}


@dataclass
class Query:
    sql: str
    params: dict[str, Any]
    view: str
    metric_ids: list[str] = field(default_factory=list)


def where_clause(view: str, filters: Filters, *, use_dates: bool = True) -> tuple[str, dict]:
    """User values only ever travel as bound parameters."""
    conditions, params = [], {}
    if use_dates and filters.date_from:
        conditions.append(f"{DATE_COLUMN[view]} >= :date_from")
        params["date_from"] = filters.date_from
    if use_dates and filters.date_to:
        conditions.append(f"{DATE_COLUMN[view]} <= :date_to")
        params["date_to"] = filters.date_to
    for name in ("funding_type", "category"):
        values = getattr(filters, name)
        if values:
            conditions.append(f"{name} = ANY(:{name})")
            params[name] = list(values)
    if filters.campaign_key is not None:
        conditions.append("campaign_key = :campaign_key")
        params["campaign_key"] = filters.campaign_key
    return (f"WHERE {' AND '.join(conditions)}" if conditions else ""), params


def resolve(metric_ids: list[str]) -> list[Metric]:
    catalog = load_catalog()
    unknown = [m for m in metric_ids if m not in catalog]
    if unknown:
        raise SemanticError(f"Unknown metric: {', '.join(unknown)}")
    return [catalog[m] for m in metric_ids]


def compile_query(
    metric_ids: list[str],
    dimension: str | None = None,
    filters: Filters = Filters(),
    order_by: str | None = None,
    descending: bool = True,
    limit: int = 500,
) -> Query:
    """All metrics of one query must share a view, a base and date behaviour."""
    metrics = resolve(metric_ids)
    blocked = [m for m in metrics if m.status == "unsupported"]
    if blocked:
        raise SemanticError(f"{blocked[0].name} is not available: {blocked[0].reason}")
    shapes = {(m.view, m.base, m.ignores_date_filter) for m in metrics}
    if len(shapes) != 1:
        raise SemanticError("These metrics have different grains and need separate queries")
    view, base, ignores_dates = shapes.pop()
    assert view is not None

    column = None
    if dimension:
        column = DIMENSIONS[view].get(dimension)
        if not column:
            raise SemanticError(
                f"{metrics[0].name} cannot be split by {dimension}. "
                f"Available: {', '.join(DIMENSIONS[view])}"
            )
    if ignores_dates and dimension in TIME_DIMENSIONS:
        raise SemanticError(f"{metrics[0].name} compares two fixed periods, so it has no trend")

    where, params = where_clause(view, filters, use_dates=not ignores_dates)
    source = f"analytics.{'v_campaign_sdg' if dimension == 'sdg' else view}"
    if base == "ranked_gifts":
        partition = f"PARTITION BY {column} " if column else ""
        extra = "is_collected AND donation_type = 'individual'"
        source = (
            f"(\n    SELECT *,\n"
            f"           ROW_NUMBER() OVER ({partition}ORDER BY amount_eur DESC) AS gift_rank,\n"
            f"           COUNT(*) OVER ({partition}) AS gift_total\n"
            f"    FROM {source}\n    {where + ' AND' if where else 'WHERE'} {extra}\n) AS ranked"
        )
        where = ""

    select = [f"{column} AS {dimension}"] if column else []
    for metric in metrics:
        expression = metric.expression
        if metric.null_sql_as_zero:
            expression = f"COALESCE({expression}, 0)"
        select.append(f"{expression} AS {metric.id}")
    lines = ["SELECT " + ",\n       ".join(select), f"FROM {source}"]
    if where:
        lines.append(where)
    if column:
        lines.append("GROUP BY 1")
        if dimension in TIME_DIMENSIONS and not order_by:
            lines.append("ORDER BY 1")
        else:
            key = order_by or metric_ids[0]
            if key not in metric_ids:
                raise SemanticError("order_by must be one of the requested metrics")
            lines.append(f"ORDER BY {key} {'DESC' if descending else 'ASC'} NULLS LAST, 1")
        lines.append("LIMIT :row_limit")
        params["row_limit"] = max(1, min(limit, 1000))
    return Query("\n".join(lines), params, view, metric_ids)


def run_query(connection: Connection, query: Query) -> list[dict[str, Any]]:
    return [dict(r) for r in connection.execute(text(query.sql), query.params).mappings()]


def metric_values(
    connection: Connection, metric_ids: list[str], filters: Filters = Filters()
) -> dict[str, Any]:
    """Headline values. Unsupported metrics come back as None, never as a number."""
    values: dict[str, Any] = dict.fromkeys(metric_ids)
    groups: dict[tuple, list[str]] = {}
    for metric in resolve(metric_ids):
        if metric.status != "unsupported":
            groups.setdefault((metric.view, metric.base, metric.ignores_date_filter), []).append(
                metric.id
            )
    for ids in groups.values():
        values.update(run_query(connection, compile_query(ids, filters=filters))[0])
    return values


def format_value(value: Any, unit: str) -> str:
    """One formatter, so the web app, the assistant and the docs print the same text."""
    if value is None:
        return "N/A"
    number = float(value)
    if unit == "eur":
        return f"€{number:,.0f}"
    if unit == "eur2":
        return f"€{number:,.2f}"
    if unit == "percent":
        return f"{number * 100:.1f}%"
    if unit == "count":
        return f"{number:,.0f}"
    return f"{number:,.2f}"
