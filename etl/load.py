"""Load the star schema inside one transaction using COPY."""

from __future__ import annotations

import json
from collections.abc import Iterable

import pandas as pd
from sqlalchemy import Connection

from etl.config import rules
from etl.transform import CleanData, Issue

STATUS = pd.DataFrame(
    [
        (1, "collected", "Collected", True),
        (2, "returned", "Returned to bank account", False),
        (3, "returned_to_wallet", "Returned to Goteo wallet", False),
    ],
    columns=["status_key", "status_code", "status_name", "is_collected"],
)
WAREHOUSE_TABLES = [
    "fact_donations", "fact_campaign_performance", "bridge_campaign_sdg", "dim_campaign",
    "dim_date", "dim_funding_type", "dim_category", "dim_sdg", "dim_gift_band",
    "dim_donation_status",
]  # fmt: skip


def copy_rows(connection: Connection, table: str, columns: list[str], rows: Iterable[tuple]) -> int:
    """COPY is one round trip, which makes 65k rows load in about a second."""
    count = 0
    with connection.connection.cursor() as cursor:  # type: ignore[attr-defined]
        with cursor.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)
                count += 1
    return count


def frame_rows(frame: pd.DataFrame) -> Iterable[tuple]:
    """Plain Python values, with None for every kind of missing value."""
    objects = frame.astype(object).where(frame.notna(), None)
    return objects.itertuples(index=False, name=None)


def build_dates() -> pd.DataFrame:
    """Whole years 2017-2019, because Power BI time intelligence needs complete years."""
    days = pd.Series(pd.date_range("2017-01-01", "2019-12-31"))
    window = rules()["stable_window"]
    start, end = pd.Timestamp(window["start"]), pd.Timestamp(window["end"])
    return pd.DataFrame(
        {
            "date_key": date_key(days),
            "full_date": days.dt.date,
            "year": days.dt.year,
            "quarter": days.dt.quarter,
            "month": days.dt.month,
            "month_name": days.dt.month_name(),
            "month_start": days.dt.to_period("M").dt.start_time.dt.date,
            "year_month": days.dt.strftime("%Y-%m"),
            "iso_weekday": days.dt.day_of_week + 1,
            "weekday_name": days.dt.day_name(),
            "is_stable_window": days.between(start, end),
        }
    )


def date_key(series: pd.Series) -> pd.Series:
    return series.dt.strftime("%Y%m%d").astype(int)


def load_warehouse(connection: Connection, clean: CleanData, run_id: int) -> int:
    """Full refresh. TRUNCATE is transactional in PostgreSQL, so a failure keeps the old data."""
    labels = rules()["labels"]
    connection.exec_driver_sql("TRUNCATE " + ", ".join(f"warehouse.{t}" for t in WAREHOUSE_TABLES))

    def put(table: str, frame: pd.DataFrame) -> int:
        return copy_rows(connection, f"warehouse.{table}", list(frame.columns), frame_rows(frame))

    funding = pd.DataFrame(
        [(i, code, name) for i, (code, name) in enumerate(labels["funding_type"].items(), 1)],
        columns=["funding_type_key", "source_code", "funding_type"],
    )
    bands = pd.DataFrame(
        [(b["key"], b["name"], b["min"]) for b in rules()["gift_bands"]],
        columns=["gift_band_key", "gift_band", "min_amount"],
    )
    put("dim_date", build_dates())
    put("dim_funding_type", funding)
    put("dim_donation_status", STATUS)
    put("dim_category", clean.categories)
    put("dim_sdg", clean.sdgs)
    put("dim_gift_band", bands)

    funding_keys = funding.set_index("source_code")["funding_type_key"]
    camps = clean.campaigns.assign(
        funding_type_key=clean.campaigns["funding_type_code"].map(funding_keys),
        published_date_key=date_key(clean.campaigns["published_date"]),
    )
    put("dim_campaign", camps[[
        "campaign_key", "project_id", "campaign_name", "url", "funding_type_key", "category_key",
        "matchfunding_call", "language", "legal_type", "location", "published_date",
        "finished_date", "goal_reached_date", "duration_days", "is_successful", "min_goal",
        "max_goal",
    ]])  # fmt: skip
    put("fact_campaign_performance", camps[[
        "campaign_key", "published_date_key", "published_amount", "published_matched",
        "published_returned", "published_reinvested", "published_pct_reached", "backers",
        "new_backers", "returning_backers", "days_to_goal", "rewards_offered",
    ]])  # fmt: skip
    weights = clean.campaign_sdg["allocation_weight"].round(8)
    put("bridge_campaign_sdg", clean.campaign_sdg.assign(allocation_weight=weights))

    status_keys = STATUS.set_index("status_code")["status_key"]
    gifts = clean.donations.assign(
        date_key=date_key(clean.donations["donated_at"]),
        status_key=clean.donations["status_code"].map(status_keys),
        run_id=run_id,
    )
    return put("fact_donations", gifts[[
        "donation_key", "campaign_key", "date_key", "status_key", "gift_band_key", "donated_at",
        "amount_eur", "donation_type", "is_anonymous", "received_match", "reward_declined",
        "has_message", "is_duplicate_candidate", "is_outlier", "run_id",
    ]])  # fmt: skip


def load_quality(
    connection: Connection,
    run_id: int,
    issues: list[Issue],
    profile: pd.DataFrame,
    checks: pd.DataFrame,
) -> None:
    copy_rows(
        connection,
        "ops.data_quality_issues",
        ["run_id", "rule_code", "severity", "entity", "description", "action", "record_count",
         "amount_eur", "samples"],
        [(run_id, i.rule_code, i.severity, i.entity, i.description, i.action, i.record_count,
          i.amount_eur, json.dumps(i.samples, ensure_ascii=False)) for i in issues],
    )  # fmt: skip
    for table, frame in (("ops.column_profile", profile), ("ops.reconciliation", checks)):
        frame = frame.assign(run_id=run_id)
        copy_rows(connection, table, list(frame.columns), frame_rows(frame))
