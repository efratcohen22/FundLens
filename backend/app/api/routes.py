"""HTTP routes for dashboards, reference data and monitoring."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from backend.app.api.deps import ActiveFilters, Db
from backend.app.schemas import (
    BackerPoint,
    Breakdown,
    CampaignDetail,
    CampaignPage,
    CohortCell,
    DataQuality,
    EtlStatus,
    FilterOptions,
    GiftBand,
    MetricDefinition,
    MetricValue,
    SourceInfo,
    TrendPoint,
)
from backend.app.services import analytics, campaigns, quality, reference

router = APIRouter()


@router.get("/kpis/{page}", tags=["analytics"])
def get_kpis(
    page: Literal["executive", "donors", "campaigns"], db: Db, filters: ActiveFilters
) -> list[MetricValue]:
    """Headline metrics of one page. Metrics the data cannot support have value null and a reason."""
    return analytics.kpis(db, analytics.SETS[page], filters)


@router.get("/funding/trend", tags=["analytics"])
def get_funding_trend(db: Db, filters: ActiveFilters) -> list[TrendPoint]:
    """Collected funding by month. Compare months only where is_stable_window is true."""
    return analytics.funding_trend(db, filters)


@router.get("/breakdown", tags=["analytics"])
def get_breakdown(
    db: Db,
    filters: ActiveFilters,
    metric: Annotated[list[str], Query(min_length=1, max_length=8)],
    dimension: Annotated[str, Query(max_length=40)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Breakdown:
    """Any catalog metrics that share a grain, split by one governed dimension."""
    return analytics.breakdown(db, metric, dimension, filters, limit)


@router.get("/donors/backers", tags=["donors"])
def get_backers(db: Db, filters: ActiveFilters) -> list[BackerPoint]:
    """New and returning backers by campaign launch month, as published by Goteo."""
    return analytics.backer_trend(db, filters)


@router.get("/donors/segments", tags=["donors"])
def get_segments(db: Db, filters: ActiveFilters) -> list[GiftBand]:
    """Gift-size segments. They describe gifts, not people."""
    return analytics.gift_segments(db, filters)


@router.get("/donors/cohorts", tags=["donors"])
def get_cohorts(db: Db) -> list[CohortCell]:
    """Campaign launch cohorts. Donor cohorts are impossible without a persistent donor ID."""
    return analytics.launch_cohorts(db)


@router.get("/campaigns", tags=["campaigns"])
def get_campaigns(
    db: Db,
    filters: ActiveFilters,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort: campaigns.SortKey = "collected_amount",
    direction: Literal["asc", "desc"] = "desc",
    search: Annotated[str | None, Query(max_length=100)] = None,
    successful: bool | None = None,
) -> CampaignPage:
    """Paged campaign list. The date filter applies to the launch date."""
    return campaigns.list_campaigns(
        db, filters, page=page, page_size=page_size, sort=sort,
        descending=direction == "desc", search=search, successful=successful,
    )  # fmt: skip


@router.get("/campaigns/{campaign_key}", tags=["campaigns"])
def get_campaign(campaign_key: int, db: Db) -> CampaignDetail:
    found = campaigns.campaign_detail(db, campaign_key)
    if not found:
        raise HTTPException(404, "Campaign not found")
    return found


@router.get("/data-quality", tags=["monitoring"])
def get_data_quality(db: Db) -> DataQuality:
    return quality.data_quality(db)


@router.get("/etl/status", tags=["monitoring"])
def get_etl_status(db: Db) -> EtlStatus:
    return quality.etl_status(db)


@router.get("/metrics", tags=["reference"])
def get_metrics() -> list[MetricDefinition]:
    """The governed metric catalog, including metrics this dataset cannot support."""
    return reference.metric_definitions()


@router.get("/filters", tags=["reference"])
def get_filter_options(db: Db) -> FilterOptions:
    return reference.filter_options(db)


@router.get("/sources", tags=["reference"])
def get_sources() -> SourceInfo:
    return reference.source_info()
