"""The semantic layer against the independent pandas answer key."""

from __future__ import annotations

from datetime import date

import pytest

from ai.evaluation.answer_key import RAW, key
from semantic.catalog import load_catalog
from semantic.engine import DIMENSIONS, Filters, SemanticError, compile_query, metric_values, run_query

CATALOG = load_catalog()
AVAILABLE = [m for m in CATALOG.values() if m.status != "unsupported"]
PAIRS = {
    "total_collected_funding": "collected_total", "gross_pledged_funding": "pledged_total",
    "individual_contributions": "individual_total", "institutional_matching": "matching_total",
    "matching_share": "matching_share", "refund_rate": "refund_rate", "funding_growth_rate": "growth",
    "total_donations": "donation_count", "average_donation": "average_gift", "median_donation": "median_gift",
    "anonymous_donation_share": "anonymous_share", "top_gift_concentration": "top_decile",
    "campaigns_launched": "campaign_count", "campaign_success_rate": "success_rate",
    "campaign_goal_achievement": "goal_achievement", "average_days_to_goal": "days_to_goal",
    "campaign_backers": "backers", "new_backers": "new_backers", "returning_backer_share": "returning_share",
    "returning_backers": "returning_backers", "gifts_per_backer": "gifts_per_backer",
}  # fmt: skip


def test_every_available_metric_has_an_independent_answer():
    assert {m.id for m in AVAILABLE} == set(PAIRS)


@pytest.mark.db
@pytest.mark.parametrize(("metric", "answer"), PAIRS.items())
def test_sql_matches_pandas(db, metric, answer):
    if not (RAW / "Goteo_donations_detail_v3.csv").exists():
        pytest.skip("raw files are missing")
    assert float(metric_values(db, [metric])[metric]) == pytest.approx(key()[answer], rel=1e-9)


@pytest.mark.db
@pytest.mark.parametrize("metric", AVAILABLE, ids=lambda m: m.id)
def test_every_metric_runs_for_every_dimension(db, metric):
    for dimension in DIMENSIONS[metric.view]:
        if metric.ignores_date_filter and dimension in ("month", "quarter", "year"):
            continue
        assert run_query(db, compile_query([metric.id], dimension, limit=5))


@pytest.mark.db
@pytest.mark.parametrize("dimension", ["month", "category", "funding_type", "gift_band", "language"])
def test_additive_metric_parts_equal_total(db, dimension):
    rows = run_query(db, compile_query(["total_collected_funding"], dimension, limit=1000))
    total = metric_values(db, ["total_collected_funding"])["total_collected_funding"]
    assert sum(r["total_collected_funding"] for r in rows) == total


@pytest.mark.db
def test_empty_period_gives_zero_money_and_no_ratio(db):
    values = metric_values(
        db, ["total_collected_funding", "average_donation"], Filters(date(2030, 1, 1), date(2030, 2, 1))
    )
    assert values == {"total_collected_funding": 0, "average_donation": None}


@pytest.mark.parametrize(
    "metric", [m for m in CATALOG.values() if m.status == "unsupported"], ids=lambda m: m.id
)
def test_unsupported_metrics_never_compile(metric):
    with pytest.raises(SemanticError, match="not available"):
        compile_query([metric.id])


def test_mixed_grains_are_refused():
    with pytest.raises(SemanticError, match="different grains"):
        compile_query(["total_collected_funding", "campaign_success_rate"])


def test_filter_values_are_bound_and_never_in_the_sql():
    nasty = "x'; DROP TABLE warehouse.fact_donations; --"
    query = compile_query(["total_collected_funding"], "month", Filters(category=(nasty,)))
    assert "DROP" not in query.sql
    assert query.params["category"] == [nasty]


def test_unknown_dimension_and_metric_are_refused():
    with pytest.raises(SemanticError, match="cannot be split"):
        compile_query(["total_collected_funding"], "donor")
    with pytest.raises(SemanticError, match="Unknown metric"):
        compile_query(["made_up"])
