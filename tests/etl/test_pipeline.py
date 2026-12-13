"""The whole pipeline on the real files, in the separate test database."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from etl.config import RAW_DIR, rules, settings

pytestmark = pytest.mark.db
TEST_DB = "fundlens_test"


@pytest.fixture(scope="module")
def loaded():
    from etl.pipeline import run

    if not (RAW_DIR / rules()["source"]["donations"]).exists():
        pytest.skip("raw files are missing (python scripts/download_data.py)")
    engine = create_engine(settings.url(database=TEST_DB))
    try:
        engine.connect().close()
    except OperationalError:
        if os.getenv("CI"):
            raise
        pytest.skip(f"database {TEST_DB} is not available")
    assert run(force=True, database=TEST_DB, reports=False) == "success"
    with engine.connect() as connection:
        yield connection
    engine.dispose()


def value(connection, sql):
    return connection.execute(text(sql)).scalar_one()


def test_every_source_row_is_loaded_or_quarantined(loaded):
    row = loaded.execute(text(
        "SELECT rows_extracted, rows_loaded, rows_quarantined FROM analytics.v_etl_runs "
        "WHERE status = 'success' ORDER BY run_id DESC LIMIT 1"
    )).one()  # fmt: skip
    assert tuple(row) == (75_840, 65_551, 10_289)
    assert value(loaded, "SELECT COUNT(*) FROM warehouse.fact_donations") == 65_551


def test_control_totals_and_reconciliation(loaded):
    expected = rules()["control_totals"]
    assert value(loaded, "SELECT COUNT(*) FROM warehouse.dim_campaign") == expected["campaigns"]
    assert value(loaded, "SELECT SUM(backers) FROM analytics.v_campaigns") == expected["published_backers"]
    assert value(loaded, "SELECT bool_and(passed) FROM analytics.v_reconciliation")


def test_joins_do_not_multiply_money(loaded):
    assert value(loaded, "SELECT SUM(amount_eur) FROM warehouse.fact_donations") == value(
        loaded, "SELECT SUM(pledged_amount) FROM analytics.v_campaigns"
    )
    assert value(loaded, "SELECT COUNT(*) - COUNT(DISTINCT campaign_key) FROM analytics.v_campaigns") == 0


def test_second_run_is_skipped(loaded):
    from etl.pipeline import run

    loaded.rollback()
    assert run(database=TEST_DB, reports=False) == "skipped"
