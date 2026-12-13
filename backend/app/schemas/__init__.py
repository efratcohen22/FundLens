"""Response models. They are the contract the frontend types are written against."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Status = Literal["supported", "proxy", "unsupported"]


class MetricValue(BaseModel):
    id: str
    name: str
    unit: str
    status: Status
    value: float | None = Field(description="None when the data cannot support the metric")
    formatted: str
    definition: str
    limitations: str
    reason: str | None = None
    alternatives: list[str] = []
    ignores_date_filter: bool = False


class MetricDefinition(BaseModel):
    id: str
    name: str
    group: str
    status: Status
    unit: str
    definition: str
    formula: str
    view: str | None
    denominator: str | None
    filters: str
    exclusions: str
    currency: str
    time_grain: str
    null_handling: str
    zero_handling: str
    limitations: str
    reason: str | None
    alternatives: list[str]
    synonyms: list[str]
    sql: str | None
    dax: str | None


class TrendPoint(BaseModel):
    month: date
    is_stable_window: bool
    collected: float
    individual: float
    matched: float
    donations: int


class Breakdown(BaseModel):
    dimension: str
    metrics: list[str]
    rows: list[dict[str, Any]]


class BackerPoint(BaseModel):
    month: date
    new_backers: int
    returning_backers: int
    returning_share: float | None
    is_stable_window: bool


class GiftBand(BaseModel):
    gift_band: str
    gifts: int
    amount: float
    share_of_gifts: float
    share_of_amount: float


class CohortCell(BaseModel):
    launch_quarter: date
    campaigns: int
    week: int
    cumulative_share: float


class Campaign(BaseModel):
    campaign_key: int
    campaign_name: str
    url: str | None
    funding_type: str
    category: str
    language: str
    legal_type: str
    published_date: date
    finished_date: date
    duration_days: int
    is_successful: bool
    min_goal: float
    collected_amount: float
    pledged_amount: float
    matched_collected: float
    goal_achievement: float
    backers: int
    new_backers: int | None
    returning_backers: int | None
    days_to_goal: int | None


class CampaignPage(BaseModel):
    items: list[Campaign]
    total: int
    page: int
    page_size: int


class DailyPoint(BaseModel):
    day: date
    individual: float
    matched: float


class CampaignDetail(BaseModel):
    campaign: Campaign
    daily: list[DailyPoint]


class FilterOptions(BaseModel):
    funding_types: list[str]
    categories: list[str]
    date_min: date
    date_max: date
    stable_start: date
    stable_end: date


class EtlRun(BaseModel):
    run_id: int
    started_at: datetime
    finished_at: datetime | None
    status: str
    rows_extracted: int | None
    rows_loaded: int | None
    rows_quarantined: int | None
    duration_seconds: float | None


class EtlStatus(BaseModel):
    last_success: EtlRun | None
    runs: list[EtlRun]


class QualityIssue(BaseModel):
    rule_code: str
    severity: str
    entity: str
    description: str
    action: str
    record_count: int
    amount_eur: float | None


class ReconciliationCheck(BaseModel):
    check_name: str
    expected: float
    actual: float
    difference: float
    passed: bool
    note: str | None


class ColumnProfile(BaseModel):
    source_table: str
    column_name: str
    row_count: int
    missing_count: int
    distinct_count: int
    completeness: float


class DataQuality(BaseModel):
    last_run: EtlRun | None
    issues: list[QualityIssue]
    reconciliation: list[ReconciliationCheck]
    columns: list[ColumnProfile]


class SourceFile(BaseModel):
    name: str
    bytes: int
    sha256: str


class SourceInfo(BaseModel):
    title: str
    doi: str
    version: str
    license: str
    url: str
    files: list[SourceFile]


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    assistant_mode: Literal["live", "demo"]
