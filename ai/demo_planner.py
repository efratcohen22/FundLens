"""Deterministic planner for demo mode. Keyword rules, no model involved."""

from __future__ import annotations

import calendar
import re
from datetime import date
from functools import lru_cache

from ai.models import Dimension, Plan
from semantic.catalog import Metric, load_catalog
from semantic.engine import DIMENSIONS

MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
MONTHS |= {name.lower(): i for i, name in enumerate(calendar.month_abbr) if name}
CATEGORIES = {
    "citizen participation": "Citizen participation", "culture": "Culture", "cultural": "Culture",
    "democratic values": "Democratic values", "ecology": "Ecology", "environment": "Ecology",
    "education": "Education", "employment": "Employment", "free & libre software": "Free & libre software",
    "libre software": "Free & libre software", "open source": "Free & libre software",
    "gender equality": "Gender equality", "health & care": "Health & care", "health": "Health & care",
    "journalism": "Independent journalism", "open data": "Open data", "solidarity": "Solidarity",
}  # fmt: skip
FUNDING_TYPES = {
    "standard": "Standard crowdfunding", "match-funding campaign": "Live match-funding",
    "match-funded": "Live match-funding", "live match": "Live match-funding",
    "end-of-campaign": "End-of-campaign matcher",
}  # fmt: skip
DIMENSION_WORDS: list[tuple[str, Dimension]] = [
    (r"gift[- ]size|gift band|size of (the )?gift|donation size|segment", "gift_band"),
    (r"funding types?|matched (vs|versus|and|or)|standard (vs|versus|and|or)|type of funding", "funding_type"),
    (r"categor(y|ies)|social commitments?|causes?\b|program areas?", "category"),
    (r"sdgs?\b|sustainable development", "sdg"),
    (r"weekdays?|days? of the week", "weekday"),
    (r"monthly|by month|per month|each month|over time|trend|which months?|months?\b.*(strongest|best|highest|lowest|weakest|worst)|(strongest|best|highest|lowest|weakest|worst)\b.*\bmonths?", "month"),
    (r"quarterly|by quarter|per quarter|each quarter|which quarter", "quarter"),
    (r"yearly|by year|per year|each year|annual", "year"),
    (r"languages?", "language"),
    (r"organi[sz]ers?|legal (type|form)|organi[sz]ation types?", "legal_type"),
    (r"donation status|by status|returned to (bank|wallet)", "donation_status"),
    (r"(which|top|largest|biggest|best|highest|leading|rank\w*)\b.*\bcampaigns?|by campaign|per campaign", "campaign"),
]  # fmt: skip
RANKING = re.compile(
    r"\b(top|largest|biggest|highest|best|most|lowest|worst|least|smallest|strongest|weakest|rank\w*)\b"
)
ASCENDING = re.compile(r"\b(lowest|worst|least|smallest|weakest|fewest)\b")
DEFINITION = re.compile(
    r"\b(defin\w+|what does .* mean|meaning of|how (is|are|do you) .*(calculat|comput|measur)\w*|explain the metric)\b"
)
QUALITY = re.compile(
    r"data quality|quarantin|missing values|completeness|reconcil|data issues|anomal|last (load|refresh|update)|how (fresh|current|reliable) is|quality issues"
)
FORECAST = re.compile(r"\b(forecast|predict\w*|projection|next (year|month|quarter)|will (we|be|the))\b")
OUTSIDE = re.compile(r"\b(uja|federation|weather|bitcoin|stock|election|recipe|joke|poem|capital of|kickstarter|gofundme|translate|news)\b")  # fmt: skip
DOMAIN = re.compile(
    r"\b(campaigns?|donations?|donors?|funding|fund|gifts?|backers?|goteo|raised|goal|match\w*|money)\b"
)
# Phrases whose plain reading beats the catalog synonyms.
PHRASES: list[tuple[str, str]] = [
    (r"how (long|many days|quickly|fast)\b|days .*(reach|goal)", "average_days_to_goal"),
    (r"(supported|backed|given|donated)\b.*\b(before|previously|already)", "returning_backer_share"),
    (r"how much (money |funding )?(was|were|did|has|have).*(collect|rais)", "total_collected_funding"),
    (
        r"(most|least) (money|funding)|raised the (most|least)|(money|funding) raised",
        "total_collected_funding",
    ),
    (r"how many (campaigns|projects)(?!.*(reach|succe|fail))", "campaigns_launched"),
    (r"how many (donations|gifts|contributions)", "total_donations"),
    (r"(share|percent\w*|proportion|part) of .*(match|institution)", "matching_share"),
    (r"(how much|total|amount).*(institution\w*|match\w*)", "institutional_matching"),
    (r"share of .*(return)", "returning_backer_share"),
    (r"how many .*(new) (donors|backers)", "new_backers"),
    (r"succe(ed|ss)|reach\w* (their|its|the) (minimum |funding )?goals?", "campaign_success_rate"),
]


@lru_cache
def _vocabulary() -> list[tuple[str, Metric]]:
    pairs = []
    for metric in load_catalog().values():
        for phrase in [metric.name.lower(), metric.id.replace("_", " "), *metric.synonyms]:
            pairs.append((phrase.lower(), metric))
    return sorted(pairs, key=lambda p: -len(p[0]))


def find_metric(question: str) -> Metric | None:
    """Unsupported metrics first, so "donor retention" never turns into something else."""
    catalog = load_catalog()
    matches = [
        (len(phrase), metric)
        for phrase, metric in _vocabulary()
        if re.search(rf"\b{re.escape(phrase)}\b", question)
    ]
    blocked = [m for m in matches if m[1].status == "unsupported"]
    if blocked and not re.search(r"top campaigns?|gift", question):
        return blocked[0][1]
    for pattern, metric_id in PHRASES:
        if re.search(pattern, question):
            return catalog[metric_id]
    return matches[0][1] if matches else None


def find_dates(question: str) -> tuple[date | None, date | None]:
    """Understands "March 2018", "2018", "between May 2017 and June 2018", "Q1 2018" and ISO dates."""
    iso = [date.fromisoformat(d) for d in re.findall(r"\b20\d\d-[01]\d-[0-3]\d\b", question)]
    if iso:
        return min(iso), max(iso)
    quarter = re.search(r"\bq([1-4]) (20\d\d)\b", question)
    if quarter:
        q, year = int(quarter[1]), int(quarter[2])
        return date(year, 3 * q - 2, 1), _month_end(year, 3 * q)
    names = "|".join(sorted(MONTHS, key=len, reverse=True))
    spans = [(int(y), MONTHS[m]) for m, y in re.findall(rf"\b({names})\.? (20\d\d)\b", question)]
    if spans:
        (y1, m1), (y2, m2) = min(spans), max(spans)
        return date(y1, m1, 1), _month_end(y2, m2)
    years = [int(y) for y in re.findall(r"\b(20\d\d)\b", question)]
    if years:
        return date(min(years), 1, 1), date(max(years), 12, 31)
    return None, None


def _month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def _usable(plan: Plan) -> bool:
    """The previous plan comes from the browser, so its metric is looked up, not trusted."""
    metric = load_catalog().get(plan.metrics[0]) if plan.metrics else None
    return metric is not None and metric.status != "unsupported"


def make_plan(question: str, previous: Plan | None = None) -> Plan:
    q = " ".join(question.lower().replace("match funding", "match-funding").split())
    if OUTSIDE.search(q):
        return Plan(
            intent="out_of_scope",
            reason="I only answer questions about the Goteo crowdfunding dataset, 2017 to 2019.",
        )
    if QUALITY.search(q):
        return Plan(intent="data_quality")
    if FORECAST.search(q):
        return Plan(
            intent="unsupported",
            reason="The data describes 2017 to 2019. FundLens reports observed results and does not forecast.",
        )
    # Filter words such as "match-funded campaigns" must not be read as a metric.
    metric = find_metric(re.sub(r"match-funded|match-funding campaigns?|live match", "", q)) or find_metric(q)
    dimension = next((d for pattern, d in DIMENSION_WORDS if re.search(pattern, q)), None)
    date_from, date_to = find_dates(q)
    categories = sorted({v for k, v in CATEGORIES.items() if re.search(rf"\b{re.escape(k)}\b", q)})
    types = sorted({v for k, v in FUNDING_TYPES.items() if k in q})
    if len(types) > 1 and not dimension:
        dimension = "funding_type"  # two types in one question means a comparison
    if dimension == "funding_type":
        types = []
    if dimension == "category":
        categories = []

    if DEFINITION.search(q) and metric:
        return Plan(intent="definition", metrics=[metric.id])
    if metric and metric.status == "unsupported":
        return Plan(intent="unsupported", metrics=[metric.id], reason=metric.reason)
    followed = False
    changes_previous = bool(dimension or date_from or categories or types)
    if not metric and previous and changes_previous and _usable(previous):
        metric, followed = load_catalog()[previous.metrics[0]], True
        date_from, date_to = date_from or previous.date_from, date_to or previous.date_to
        categories = categories or (previous.category if dimension != "category" else [])
        types = types or (previous.funding_type if dimension != "funding_type" else [])
    if not metric and dimension and (DOMAIN.search(q) or RANKING.search(q)):
        metric = load_catalog()["total_collected_funding"]
    if not metric:
        return Plan(
            intent="out_of_scope",
            reason="I could not match this question to a governed metric. Try asking about funding, campaigns, gifts or backers.",
        )

    if dimension and metric.view and dimension not in DIMENSIONS[metric.view]:
        return Plan(
            intent="unsupported", metrics=[metric.id],
            reason=f"{metric.name} is not available by {dimension.replace('_', ' ')}. "
            f"It can be split by {', '.join(d.replace('_', ' ') for d in DIMENSIONS[metric.view])}.",
        )  # fmt: skip
    ranking = bool(RANKING.search(q))
    if dimension in ("month", "quarter", "year"):
        intent = "ranking" if ranking else "trend"
    elif dimension:
        intent = "ranking" if ranking or dimension == "campaign" else "breakdown"
    else:
        intent = "metric_value"
    asked = re.search(r"\b(?:top|best|largest|biggest|first) (\d{1,2})\b", q)
    limit = int(asked[1]) if asked else (36 if intent == "trend" else 10 if dimension == "campaign" else 20)
    return Plan(
        intent=intent, metrics=[metric.id], dimension=dimension, date_from=date_from, date_to=date_to,
        category=categories, funding_type=types, descending=not ASCENDING.search(q), limit=limit,
        reason="Continues the previous question." if followed else None,
    )  # fmt: skip
