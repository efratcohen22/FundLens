"""Campaign list and detail."""

from __future__ import annotations

from typing import Any, Literal

from sqlalchemy import Connection, text

from backend.app.schemas import Campaign, CampaignDetail, CampaignPage, DailyPoint
from semantic.engine import Filters, where_clause

SortKey = Literal["collected_amount", "goal_achievement", "backers", "published_date", "min_goal",
                  "campaign_name", "days_to_goal"]  # fmt: skip
COLUMNS = ", ".join(Campaign.model_fields)


def list_campaigns(
    db: Connection, filters: Filters, *, page: int, page_size: int, sort: SortKey,
    descending: bool, search: str | None, successful: bool | None,
) -> CampaignPage:  # fmt: skip
    where, params = where_clause("v_campaigns", filters)
    conditions: list[str] = []
    values: dict[str, Any] = dict(params)
    if search:
        conditions.append("campaign_name ILIKE :search ESCAPE '\\'")
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        values["search"] = f"%{escaped}%"
    if successful is not None:
        conditions.append("is_successful = :successful")
        values["successful"] = successful
    if conditions:
        where = f"{where} AND " if where else "WHERE "
        where += " AND ".join(conditions)
    total = db.execute(text(f"SELECT COUNT(*) FROM analytics.v_campaigns {where}"), values).scalar_one()
    # `sort` is one of the literals above, validated by FastAPI before it gets here.
    rows = db.execute(
        text(f"""SELECT {COLUMNS} FROM analytics.v_campaigns {where}
                 ORDER BY {sort} {"DESC" if descending else "ASC"} NULLS LAST, campaign_key
                 LIMIT :limit OFFSET :offset"""),
        {**values, "limit": page_size, "offset": (page - 1) * page_size},
    ).mappings()
    return CampaignPage(items=[Campaign(**r) for r in rows], total=total, page=page, page_size=page_size)


def campaign_detail(db: Connection, campaign_key: int) -> CampaignDetail | None:
    key = {"key": campaign_key}
    row = (
        db.execute(text(f"SELECT {COLUMNS} FROM analytics.v_campaigns WHERE campaign_key = :key"), key)
        .mappings()
        .first()
    )
    if not row:
        return None
    daily = db.execute(
        text("""
        SELECT donation_date AS day,
               COALESCE(SUM(amount_eur) FILTER (WHERE donation_type = 'individual'), 0)          AS individual,
               COALESCE(SUM(amount_eur) FILTER (WHERE donation_type = 'institutional_match'), 0) AS matched
        FROM analytics.v_donations
        WHERE campaign_key = :key GROUP BY 1 ORDER BY 1"""),
        key,
    ).mappings()
    return CampaignDetail(campaign=Campaign(**row), daily=[DailyPoint(**d) for d in daily])
