"""SQLAlchemy models for the FundLens star schema.

Schemas
  warehouse  dimensions, facts, bridge (owner only)
  ops        ETL runs, quality issues, reconciliation, metric catalog (owner only)
  analytics  views created by database/apply_views.py (the only schema readers see)
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

Money = Numeric(14, 2)


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class DimDate(Base):
    """Grain: one calendar day."""

    __tablename__ = "dim_date"
    __table_args__ = {"schema": "warehouse"}
    date_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    full_date: Mapped[date] = mapped_column(Date, unique=True)
    year: Mapped[int] = mapped_column(SmallInteger)
    quarter: Mapped[int] = mapped_column(SmallInteger)
    month: Mapped[int] = mapped_column(SmallInteger)
    month_name: Mapped[str] = mapped_column(String(9))
    month_start: Mapped[date] = mapped_column(Date, index=True)
    year_month: Mapped[str] = mapped_column(String(7))
    iso_weekday: Mapped[int] = mapped_column(SmallInteger)
    weekday_name: Mapped[str] = mapped_column(String(9))
    is_stable_window: Mapped[bool] = mapped_column(Boolean)


class DimFundingType(Base):
    __tablename__ = "dim_funding_type"
    __table_args__ = {"schema": "warehouse"}
    funding_type_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    source_code: Mapped[str] = mapped_column(String(60), unique=True)
    funding_type: Mapped[str] = mapped_column(String(60), unique=True)


class DimDonationStatus(Base):
    __tablename__ = "dim_donation_status"
    __table_args__ = {"schema": "warehouse"}
    status_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    status_code: Mapped[str] = mapped_column(String(30), unique=True)
    status_name: Mapped[str] = mapped_column(String(40))
    is_collected: Mapped[bool] = mapped_column(Boolean)


class DimCategory(Base):
    """Goteo "social commitment" chosen by the campaign owner."""

    __tablename__ = "dim_category"
    __table_args__ = {"schema": "warehouse"}
    category_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    category_name: Mapped[str] = mapped_column(String(60), unique=True)
    source_title: Mapped[str] = mapped_column(String(60))


class DimSdg(Base):
    __tablename__ = "dim_sdg"
    __table_args__ = {"schema": "warehouse"}
    sdg_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    sdg_name: Mapped[str] = mapped_column(String(80), unique=True)
    full_title: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)


class DimGiftBand(Base):
    """Configurable gift-size segments (config/business_rules.yaml)."""

    __tablename__ = "dim_gift_band"
    __table_args__ = {"schema": "warehouse"}
    gift_band_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    gift_band: Mapped[str] = mapped_column(String(40), unique=True)
    min_amount: Mapped[Decimal] = mapped_column(Money)


class DimCampaign(Base):
    """Grain: one campaign. Descriptive attributes only; results live in the fact."""

    __tablename__ = "dim_campaign"
    __table_args__ = (
        CheckConstraint("finished_date >= published_date", name="dates_ordered"),
        CheckConstraint("min_goal > 0", name="goal_positive"),
        {"schema": "warehouse"},
    )
    campaign_key: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    project_id: Mapped[str] = mapped_column(Text, unique=True)
    campaign_name: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    funding_type_key: Mapped[int] = mapped_column(
        ForeignKey("warehouse.dim_funding_type.funding_type_key"), index=True
    )
    category_key: Mapped[int] = mapped_column(
        ForeignKey("warehouse.dim_category.category_key"), index=True
    )
    matchfunding_call: Mapped[str | None] = mapped_column(String(60))
    language: Mapped[str] = mapped_column(String(20))
    legal_type: Mapped[str] = mapped_column(String(30))
    location: Mapped[str | None] = mapped_column(Text)
    published_date: Mapped[date] = mapped_column(Date, index=True)
    finished_date: Mapped[date] = mapped_column(Date)
    goal_reached_date: Mapped[date | None] = mapped_column(Date)
    duration_days: Mapped[int] = mapped_column(Integer)
    is_successful: Mapped[bool] = mapped_column(Boolean)
    min_goal: Mapped[Decimal] = mapped_column(Money)
    max_goal: Mapped[Decimal] = mapped_column(Money)


class FactDonation(Base):
    """Grain: one transaction row of the source file (gift or institutional match)."""

    __tablename__ = "fact_donations"
    __table_args__ = (
        CheckConstraint("amount_eur > 0", name="amount_positive"),
        CheckConstraint(
            "donation_type IN ('individual', 'institutional_match')", name="donation_type"
        ),
        Index("ix_fact_donations_campaign_date", "campaign_key", "date_key"),
        {"schema": "warehouse"},
    )
    donation_key: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=False, comment="line number in the source CSV"
    )
    campaign_key: Mapped[int] = mapped_column(ForeignKey("warehouse.dim_campaign.campaign_key"))
    date_key: Mapped[int] = mapped_column(ForeignKey("warehouse.dim_date.date_key"), index=True)
    status_key: Mapped[int] = mapped_column(
        ForeignKey("warehouse.dim_donation_status.status_key")
    )
    gift_band_key: Mapped[int] = mapped_column(ForeignKey("warehouse.dim_gift_band.gift_band_key"))
    donated_at: Mapped[datetime] = mapped_column(DateTime)
    amount_eur: Mapped[Decimal] = mapped_column(Money)
    donation_type: Mapped[str] = mapped_column(String(20))
    is_anonymous: Mapped[bool] = mapped_column(Boolean)
    received_match: Mapped[bool] = mapped_column(Boolean)
    reward_declined: Mapped[bool] = mapped_column(Boolean)
    has_message: Mapped[bool] = mapped_column(Boolean)
    is_duplicate_candidate: Mapped[bool] = mapped_column(Boolean)
    is_outlier: Mapped[bool] = mapped_column(Boolean)
    run_id: Mapped[int] = mapped_column(ForeignKey("ops.etl_runs.run_id"))


class FactCampaignPerformance(Base):
    """Grain: one campaign. Results published by Goteo, used as control totals too."""

    __tablename__ = "fact_campaign_performance"
    __table_args__ = (
        CheckConstraint(
            "new_backers IS NULL OR new_backers + returning_backers = backers",
            name="backer_split_adds_up",
        ),
        {"schema": "warehouse"},
    )
    campaign_key: Mapped[int] = mapped_column(
        ForeignKey("warehouse.dim_campaign.campaign_key"), primary_key=True, autoincrement=False
    )
    published_date_key: Mapped[int] = mapped_column(
        ForeignKey("warehouse.dim_date.date_key"), index=True
    )
    published_amount: Mapped[Decimal] = mapped_column(Money)
    published_matched: Mapped[Decimal | None] = mapped_column(Money)
    published_returned: Mapped[Decimal | None] = mapped_column(Money)
    published_reinvested: Mapped[Decimal | None] = mapped_column(Money)
    published_pct_reached: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    backers: Mapped[int] = mapped_column(Integer)
    new_backers: Mapped[int | None] = mapped_column(Integer)
    returning_backers: Mapped[int | None] = mapped_column(Integer)
    days_to_goal: Mapped[int | None] = mapped_column(Integer)
    rewards_offered: Mapped[int | None] = mapped_column(Integer)


class BridgeCampaignSdg(Base):
    """Grain: campaign x SDG. Weights add up to 1 per campaign, so weighted sums never inflate."""

    __tablename__ = "bridge_campaign_sdg"
    __table_args__ = (
        CheckConstraint("allocation_weight > 0 AND allocation_weight <= 1", name="weight"),
        {"schema": "warehouse"},
    )
    campaign_key: Mapped[int] = mapped_column(
        ForeignKey("warehouse.dim_campaign.campaign_key"), primary_key=True
    )
    sdg_key: Mapped[int] = mapped_column(
        ForeignKey("warehouse.dim_sdg.sdg_key"), primary_key=True, index=True
    )
    allocation_weight: Mapped[Decimal] = mapped_column(Numeric(9, 8))


class EtlRun(Base):
    __tablename__ = "etl_runs"
    __table_args__ = {"schema": "ops"}
    run_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20))  # running | success | skipped | failed
    source_fingerprint: Mapped[str] = mapped_column(String(64))
    rows_extracted: Mapped[int | None] = mapped_column(Integer)
    rows_loaded: Mapped[int | None] = mapped_column(Integer)
    rows_quarantined: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)


class DataQualityIssue(Base):
    """Grain: one rule per run."""

    __tablename__ = "data_quality_issues"
    __table_args__ = (UniqueConstraint("run_id", "rule_code"), {"schema": "ops"})
    issue_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("ops.etl_runs.run_id"))
    rule_code: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(10))
    entity: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    record_count: Mapped[int] = mapped_column(Integer)
    amount_eur: Mapped[Decimal | None] = mapped_column(Money)
    samples: Mapped[list[str]] = mapped_column(JSON)


class ColumnProfile(Base):
    """Completeness of every source column."""

    __tablename__ = "column_profile"
    __table_args__ = {"schema": "ops"}
    run_id: Mapped[int] = mapped_column(ForeignKey("ops.etl_runs.run_id"), primary_key=True)
    source_table: Mapped[str] = mapped_column(String(20), primary_key=True)
    column_name: Mapped[str] = mapped_column(String(40), primary_key=True)
    row_count: Mapped[int] = mapped_column(Integer)
    missing_count: Mapped[int] = mapped_column(Integer)
    distinct_count: Mapped[int] = mapped_column(Integer)


class Reconciliation(Base):
    __tablename__ = "reconciliation"
    __table_args__ = {"schema": "ops"}
    run_id: Mapped[int] = mapped_column(ForeignKey("ops.etl_runs.run_id"), primary_key=True)
    check_name: Mapped[str] = mapped_column(String(80), primary_key=True)
    expected: Mapped[Decimal] = mapped_column(Money)
    actual: Mapped[Decimal] = mapped_column(Money)
    difference: Mapped[Decimal] = mapped_column(Money)
    passed: Mapped[bool] = mapped_column(Boolean)
    note: Mapped[str] = mapped_column(Text)


class MetricDefinition(Base):
    """Copy of semantic/metrics/metrics.yaml, so BI tools can show definitions."""

    __tablename__ = "metric_definitions"
    __table_args__ = {"schema": "ops"}
    metric_id: Mapped[str] = mapped_column(String(60), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(15))
    definition: Mapped[dict] = mapped_column(JSON)
