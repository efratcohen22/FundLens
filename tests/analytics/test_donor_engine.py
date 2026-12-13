"""Donor-level SQL on the hand-checked SYNTHETIC ledger. See tests/fixtures/README.md."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import text

from semantic.donor_engine import (
    COHORT_SQL,
    LIFECYCLE_SQL,
    RETENTION_SQL,
    RFM_SQL,
    DonorIdentityError,
    require_persistent_ids,
)

LEDGER = Path(__file__).parents[1] / "fixtures" / "donor_ledger.csv"
END = date(2023, 12, 31)


@pytest.fixture
def ledger(owner_db):
    """A temporary table: it disappears with the connection."""
    owner_db.execute(text("CREATE TEMP TABLE donor_ledger (donor_id text, gift_date date, amount numeric)"))
    rows = [line.split(",") for line in LEDGER.read_text("utf-8").split()[1:]]
    owner_db.execute(
        text("INSERT INTO donor_ledger VALUES (:a, CAST(:b AS date), :c)"),
        [{"a": a, "b": b, "c": c} for a, b, c in rows],
    )
    return owner_db


@pytest.mark.db
def test_retention(ledger):
    """Active in 2022: A, D, E, F. Back in 2023: A, D, E."""
    row = ledger.execute(text(RETENTION_SQL), {
        "prior_start": date(2022, 1, 1), "prior_end": date(2022, 12, 31),
        "current_start": date(2023, 1, 1), "current_end": END,
    }).one()  # fmt: skip
    assert (row.prior_donors, row.retained_donors, float(row.retention_rate)) == (4, 3, 0.75)


@pytest.mark.db
def test_cohorts_leave_unfinished_years_empty(ledger):
    rows = ledger.execute(text(COHORT_SQL), {"observed_until": END, "max_years": 2})
    grid = {(r.cohort_year, r.years_since): r.retained_share for r in rows}
    assert [round(float(grid[2021, n]), 3) for n in range(3)] == [1.0, 0.333, 0.667]
    assert round(float(grid[2022, 1]), 3) == 0.667
    assert grid[2022, 2] is None and grid[2023, 1] is None


@pytest.mark.db
def test_lapsed_and_reactivated(ledger):
    """B and F lapsed. C came back after 822 days. A's gaps are exactly 365 days: not lapsed."""
    row = ledger.execute(text(LIFECYCLE_SQL), {"observed_until": END, "lapse_days": 365}).one()
    assert (row.donors, row.lapsed_donors, row.reactivated_donors) == (8, 2, 1)
    assert float(row.repeat_rate) == 0.625
    assert float(row.reactivation_rate) == pytest.approx(1 / 3)


@pytest.mark.db
def test_rfm_segments(ledger):
    rows = {r.donor_id: r for r in ledger.execute(text(RFM_SQL), {"observed_until": END})}
    assert {k: r.segment for k, r in rows.items()} == {
        "A": "At risk", "B": "Dormant", "C": "New or occasional", "D": "Dormant",
        "E": "Regular", "F": "Dormant", "G": "Regular", "H": "Regular",
    }  # fmt: skip
    assert rows["E"].monetary == 1600


def test_goteo_ids_are_refused():
    require_persistent_ids("persistent")
    with pytest.raises(DonorIdentityError, match="run_length_token"):
        require_persistent_ids("run_length_token")
