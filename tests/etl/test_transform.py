"""Unit tests on small frames: each rule is shown to fire and to stay quiet."""

from __future__ import annotations

import pandas as pd
import pytest

from etl.extract import CAMPAIGN_COLUMNS, DONATION_COLUMNS, SchemaError, check_schema
from etl.transform import (
    blank_to_na,
    classify_donor_id_scope,
    flag_outliers,
    gift_band_key,
    transform_campaigns,
    transform_donations,
    yes_no,
)


def campaign(**changes) -> dict:
    row = dict.fromkeys(CAMPAIGN_COLUMNS, "NO") | {f"sdg_{i}": "0" for i in range(1, 18)}
    row |= {
        "PROJECT ID": "p1", "NAME": "One", "FUNDING TYPE": "NO MATCHFUNDING + NO MATCHER", "SC ID": "6",
        "PUBLISHED": "2018-01-01", "FINISHED": "2018-02-10", "REACH DATE": "2018-01-20", "LANG": "es",
        "LEGAL TYPE": "ONG", "STATUS": "funded", "AMOUNT": "100", "BACKERS": "5", "NEW BACKERS": "3",
        "MULTIBACKERS": "2", "MINCOST": "80", "MAXCOST": "200", "% REACHED": "125", "DAYS TO REACH": "19",
        "NUM REWARDS OFFERED": "1", "AMOUNT RETURNED": "0", "AMOUNT REINVESTED": "0", "AMOUNT MATCHED": "0",
    }  # fmt: skip
    return row | changes


def donation(**changes) -> dict:
    row = dict.fromkeys(DONATION_COLUMNS, "NO") | {
        "PROJECT ID": "p1", "D_STATUS": "Collected", "D_AMOUNT": "10", "D_USER": "1",
        "D_DATETIME": "2018-01-05 10:00:00", "SUPPORT MSG": "\\N",
    }  # fmt: skip
    return row | changes


def clean(donations: list[dict], campaigns: list[dict] | None = None):
    issues: list = []
    frame, bridge = transform_campaigns(pd.DataFrame(campaigns or [campaign()]), issues)
    raw = pd.DataFrame(donations)
    raw["source_row"] = range(2, len(raw) + 2)
    good, bad, scope = transform_donations(raw, frame, issues)
    return frame, bridge, good, bad, scope, {i.rule_code: i for i in issues}


def test_null_tokens_become_missing():
    result = blank_to_na(pd.Series(["\\N", "", " #VALUE! ", "x"]))
    assert result.isna().tolist() == [True, True, True, False]


def test_yes_no_accepts_matcher_names():
    assert yes_no(pd.Series(["SI", "YES", "NO", "", "matcher-name"])).tolist() == [
        True,
        True,
        False,
        False,
        True,
    ]


@pytest.mark.parametrize(
    ("codes", "scope"),
    [
        ([1, 1, 2, 3, 0, 3, 4], "run_length_token"),  # the pattern in the published file
        ([7, 1, 7, 2, 1], "persistent"),  # people come back: real identifiers
        ([0, 0], "unknown"),
    ],
)
def test_donor_identity_test(codes, scope):
    assert classify_donor_id_scope(pd.Series(codes)) == scope


def test_gift_bands_use_inclusive_lower_bounds():
    amounts = pd.Series([0, 19.99, 20, 49.99, 50, 99.99, 100, 499.99, 500])
    assert gift_band_key(amounts).tolist() == [1, 1, 2, 2, 3, 3, 4, 4, 5]


def test_outlier_fence_flags_only_the_extreme_gift():
    amounts = pd.Series([10, 15, 20, 25, 30, 40, 50] * 10 + [50_000])
    assert flag_outliers(amounts, 3.0).sum() == 1


def test_missing_returning_backers_are_derived():
    frame, *_, issues = clean([donation()], [campaign(MULTIBACKERS="\\N")])
    assert frame.loc[0, "returning_backers"] == 2
    assert issues["BACKER_SPLIT_DERIVED"].record_count == 1


def test_unknown_split_stays_unknown():
    frame, *_, issues = clean([donation()], [campaign(**{"NEW BACKERS": "\\N"})])
    assert pd.isna(frame.loc[0, "returning_backers"])
    assert issues["BACKER_SPLIT_MISSING"].record_count == 1


def test_orphan_donation_is_quarantined_not_dropped():
    *_, good, bad, _, issues = clean([donation(), donation(**{"PROJECT ID": "ghost", "D_AMOUNT": "40"})])
    assert (len(good), len(bad)) == (1, 1)
    assert bad["reason"].tolist() == ["ORPHAN_CAMPAIGN"]
    assert issues["ORPHAN_CAMPAIGN"].amount_eur == 40


def test_identical_gifts_are_flagged_and_kept():
    *_, good, _, _, issues = clean([donation(), donation()])
    assert len(good) == 2
    assert good["is_duplicate_candidate"].all()
    assert issues["DUPLICATE_CANDIDATE"].record_count == 2


def test_institutional_match_is_not_an_individual_gift():
    *_, good, _, _, _ = clean([donation(), donation(D_MATCHES="SI", D_USER="2")])
    assert good["donation_type"].tolist() == ["individual", "institutional_match"]


def test_sdg_weights_add_up_to_one_per_campaign():
    _, bridge, *_ = clean([donation()], [campaign(sdg_4="1", sdg_5="1", sdg_11="1")])
    assert len(bridge) == 3
    assert bridge["allocation_weight"].sum() == pytest.approx(1)


def test_duplicate_campaign_ids_stop_the_load():
    with pytest.raises(ValueError, match="not unique"):
        clean([donation()], [campaign(), campaign()])


def test_schema_drift_is_rejected_and_header_spaces_are_not():
    assert check_schema(pd.DataFrame(columns=["A "]), ["A"], "x").columns.tolist() == ["A"]
    with pytest.raises(SchemaError, match="missing columns"):
        check_schema(pd.DataFrame(columns=["A"]), ["A", "B"], "x")
