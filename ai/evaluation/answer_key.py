"""Independent answers for the benchmark.

Calculated with pandas from the raw published files. This module does not import
the ETL, the warehouse or the semantic engine, so agreement between the two is
real evidence and not the same code compared with itself.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
CATEGORY = {
    "1": "Solidarity", "2": "Free & libre software", "3": "Employment", "5": "Independent journalism",
    "6": "Education", "7": "Culture", "8": "Ecology", "10": "Open data", "11": "Democratic values",
    "12": "Citizen participation", "13": "Gender equality", "14": "Health & care",
}  # fmt: skip
TYPE = {
    "NO MATCHFUNDING + NO MATCHER": "Standard crowdfunding", "MATCHFUNDING": "Live match-funding",
    "MATCHER": "End-of-campaign matcher",
}  # fmt: skip


@lru_cache
def tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    campaigns = pd.read_csv(RAW / "Goteo_dataset_coded_v2.csv", dtype=str, keep_default_na=False)
    gifts = pd.read_csv(RAW / "Goteo_donations_detail_v3.csv", dtype=str, keep_default_na=False)
    campaigns.columns = campaigns.columns.str.strip()
    gifts.columns = gifts.columns.str.strip()
    c = pd.DataFrame({
        "project": campaigns["PROJECT ID"].str.strip(), "name": campaigns["NAME"].str.strip(),
        "category": campaigns["SC ID"].str.strip().map(CATEGORY),
        "type": campaigns["FUNDING TYPE"].str.strip().map(TYPE),
        "launched": pd.to_datetime(campaigns["PUBLISHED"]), "won": campaigns["STATUS"].str.strip().eq("funded"),
        "goal": pd.to_numeric(campaigns["MINCOST"]),
    })  # fmt: skip
    for target, source in {
        "backers": "BACKERS",
        "new": "NEW BACKERS",
        "multi": "MULTIBACKERS",
        "days": "DAYS TO REACH",
    }.items():
        c[target] = pd.to_numeric(campaigns[source], errors="coerce")
    g = pd.DataFrame({
        "project": gifts["PROJECT ID"].str.strip(), "amount": pd.to_numeric(gifts["D_AMOUNT"]),
        "collected": gifts["D_STATUS"].str.strip().eq("Collected"),
        "match": ~gifts["D_MATCHES"].str.strip().str.upper().isin(["NO", ""]),
        "anonymous": gifts["D_USER"].str.strip().eq("0"), "day": pd.to_datetime(gifts["D_DATETIME"]),
    })  # fmt: skip
    g = g.merge(c[["project", "name", "category", "type"]], on="project")  # drops rows without a campaign
    return c, g


def key() -> dict[str, float | str | tuple[str, float]]:
    """Answer per benchmark id. Tuples are (group, value)."""
    c, g = tables()
    paid = g[g["collected"]]
    gifts = paid[~paid["match"]]
    split = c[c["new"].notna()]
    month = paid.groupby(paid["day"].dt.strftime("%B %Y"))["amount"].sum()
    ordered = gifts["amount"].sort_values(ascending=False)

    def top(series: pd.Series) -> tuple[str, float]:
        return str(series.idxmax()), float(series.max())

    def low(series: pd.Series) -> tuple[str, float]:
        return str(series.idxmin()), float(series.min())

    def between(frame: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
        return frame[(frame["day"] >= start) & (frame["day"] < end)]

    def rate(frame: pd.DataFrame) -> float:
        return float(frame["won"].mean())

    current = between(paid, "2018-05-01", "2019-03-01")["amount"].sum()
    prior = between(paid, "2017-05-01", "2018-03-01")["amount"].sum()
    return {
        "collected_total": float(paid["amount"].sum()),
        "pledged_total": float(g["amount"].sum()),
        "individual_total": float(gifts["amount"].sum()),
        "matching_total": float(paid[paid["match"]]["amount"].sum()),
        "matching_share": float(paid[paid["match"]]["amount"].sum() / paid["amount"].sum()),
        "refund_rate": float(g[~g["collected"]]["amount"].sum() / g["amount"].sum()),
        "growth": float(current / prior - 1),
        "donation_count": float(len(gifts)),
        "average_gift": float(gifts["amount"].mean()),
        "median_gift": float(gifts["amount"].median()),
        "anonymous_share": float(
            g[~g["match"]]["anonymous"].mean()
        ),  # all statuses, as the catalog defines it
        "top_decile": float(ordered.head(-(-len(ordered) // 10)).sum() / ordered.sum()),
        "campaign_count": float(len(c)),
        "success_rate": rate(c),
        "goal_achievement": float(g["amount"].sum() / c["goal"].sum()),
        "days_to_goal": float(c[c["won"]]["days"].mean()),
        "backers": float(c["backers"].sum()),
        "new_backers": float(split["new"].sum()),
        "returning_backers": float((split["backers"] - split["new"]).sum()),
        "gifts_per_backer": float((~g["match"]).sum() / c["backers"].sum()),
        "returning_share": float((split["backers"] - split["new"]).sum() / split["backers"].sum()),
        "best_month": top(month),
        "worst_month_2018": low(month[[m for m in month.index if m.endswith("2018")]]),
        "collected_march_2018": float(between(paid, "2018-03-01", "2018-04-01")["amount"].sum()),
        "collected_2018": float(between(paid, "2018-01-01", "2019-01-01")["amount"].sum()),
        "average_nov_2018": float(between(gifts, "2018-11-01", "2018-12-01")["amount"].mean()),
        "top_campaign": top(paid.groupby("name")["amount"].sum()),
        "most_backers_campaign": top(c.set_index("name")["backers"]),
        "top_category": top(paid.groupby("category")["amount"].sum()),
        "low_category": low(paid.groupby("category")["amount"].sum()),
        "best_success_category": top(c.groupby("category")["won"].mean()),
        "worst_success_category": low(c.groupby("category")["won"].mean()),
        "success_standard": rate(c[c["type"] == "Standard crowdfunding"]),
        "success_live_match": rate(c[c["type"] == "Live match-funding"]),
        "success_education": rate(c[c["category"] == "Education"]),
        "collected_ecology": float(paid[paid["category"] == "Ecology"]["amount"].sum()),
        "campaigns_2018": float(len(c[c["launched"].dt.year == 2018])),
        "median_journalism": float(gifts[gifts["category"] == "Independent journalism"]["amount"].median()),
        "best_type_success": top(c.groupby("type")["won"].mean()),
    }


if __name__ == "__main__":
    for name, value in key().items():
        print(f"{name:26}{value}")
