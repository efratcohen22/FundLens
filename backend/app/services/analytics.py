"""Metric queries. Everything that has a catalog entry goes through the semantic engine."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import Connection, text

from backend.app.core.cache import cache
from backend.app.schemas import BackerPoint, Breakdown, CohortCell, GiftBand, MetricValue, TrendPoint
from etl.config import rules
from semantic.engine import (
    Filters,
    compile_query,
    format_value,
    metric_values,
    resolve,
    run_query,
    where_clause,
)

EXECUTIVE = [
    "total_collected_funding", "total_donations", "average_donation", "campaign_success_rate",
    "returning_backer_share", "funding_growth_rate", "donor_retention_rate", "campaigns_launched",
    "matching_share", "refund_rate",
]  # fmt: skip
DONORS = [
    "campaign_backers", "new_backers", "returning_backers", "returning_backer_share",
    "gifts_per_backer", "median_donation", "average_donation", "anonymous_donation_share",
    "top_gift_concentration", "identifiable_donors", "donor_retention_rate", "historical_donor_value",
]  # fmt: skip
CAMPAIGNS = [
    "campaigns_launched", "campaign_success_rate", "campaign_goal_achievement", "average_days_to_goal",
    "matching_share", "institutional_matching", "gross_pledged_funding", "refund_rate", "campaign_roi",
]  # fmt: skip
SETS = {"executive": EXECUTIVE, "donors": DONORS, "campaigns": CAMPAIGNS}


def in_stable_window(month: Any) -> bool:
    window = rules()["stable_window"]
    return str(window["start"]) <= str(month) <= str(window["end"])


def kpis(db: Connection, metric_ids: list[str], filters: Filters) -> list[MetricValue]:
    def build() -> list[MetricValue]:
        values = metric_values(db, metric_ids, filters)
        return [
            MetricValue(
                id=m.id, name=m.name, unit=m.unit, status=m.status, value=values[m.id],
                formatted=format_value(values[m.id], m.unit), definition=m.definition,
                limitations=m.limitations, reason=m.reason, alternatives=m.alternatives,
                ignores_date_filter=m.ignores_date_filter,
            )
            for m in resolve(metric_ids)
        ]  # fmt: skip

    return cache.get_or_set(("kpis", tuple(metric_ids), filters), build)


def funding_trend(db: Connection, filters: Filters) -> list[TrendPoint]:
    ids = [
        "total_collected_funding",
        "individual_contributions",
        "institutional_matching",
        "total_donations",
    ]

    def build() -> list[TrendPoint]:
        return [
            TrendPoint(
                month=r["month"], is_stable_window=in_stable_window(r["month"]),
                collected=r[ids[0]], individual=r[ids[1]], matched=r[ids[2]], donations=r[ids[3]],
            )
            for r in run_query(db, compile_query(ids, "month", filters))
        ]  # fmt: skip

    return cache.get_or_set(("trend", filters), build)


def breakdown(
    db: Connection, metric_ids: list[str], dimension: str, filters: Filters, limit: int
) -> Breakdown:
    def build() -> Breakdown:
        rows = [
            {k: float(v) if isinstance(v, Decimal) else v for k, v in row.items()}
            for row in run_query(db, compile_query(metric_ids, dimension, filters, limit=limit))
        ]
        return Breakdown(dimension=dimension, metrics=metric_ids, rows=rows)

    return cache.get_or_set(("breakdown", tuple(metric_ids), dimension, filters, limit), build)


def backer_trend(db: Connection, filters: Filters) -> list[BackerPoint]:
    ids = ["new_backers", "returning_backers", "returning_backer_share"]

    def build() -> list[BackerPoint]:
        return [
            BackerPoint(
                month=r["month"], new_backers=r[ids[0]] or 0, returning_backers=r[ids[1]] or 0,
                returning_share=r[ids[2]], is_stable_window=in_stable_window(r["month"]),
            )
            for r in run_query(db, compile_query(ids, "month", filters))
        ]  # fmt: skip

    return cache.get_or_set(("backers", filters), build)


def gift_segments(db: Connection, filters: Filters) -> list[GiftBand]:
    where, params = where_clause("v_donations", filters)
    joiner = "AND" if where else "WHERE"

    def build() -> list[GiftBand]:
        rows = db.execute(
            text(f"""
            SELECT gift_band, COUNT(*) AS gifts, SUM(amount_eur) AS amount,
                   COUNT(*)::numeric / SUM(COUNT(*)) OVER ()                 AS share_of_gifts,
                   SUM(amount_eur) / NULLIF(SUM(SUM(amount_eur)) OVER (), 0) AS share_of_amount
            FROM analytics.v_donations
            {where} {joiner} is_collected AND donation_type = 'individual'
            GROUP BY gift_band_key, gift_band ORDER BY gift_band_key"""),
            params,
        ).mappings()
        return [GiftBand(**r) for r in rows]

    return cache.get_or_set(("segments", filters), build)


def launch_cohorts(db: Connection) -> list[CohortCell]:
    """Only quarters that lie fully inside the published period, so every curve is complete."""

    def build() -> list[CohortCell]:
        rows = db.execute(
            text("""
            SELECT launch_quarter, campaigns, week_since_launch AS week, cumulative_share
            FROM analytics.v_launch_cohort_funding
            WHERE launch_quarter BETWEEN '2017-04-01' AND '2019-01-01'
            ORDER BY launch_quarter, week_since_launch""")
        ).mappings()
        return [CohortCell(**r) for r in rows]

    return cache.get_or_set("cohorts", build)
