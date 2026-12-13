"""Pure cleaning functions: text frames in, typed frames plus an issue log out."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from etl.config import rules
from etl.extract import RawData


@dataclass
class Issue:
    """One data quality finding. Row-level evidence goes to the quarantine files."""

    rule_code: str
    severity: str  # error | warning | info
    entity: str
    description: str
    action: str
    record_count: int
    amount_eur: float | None = None
    samples: list[str] = field(default_factory=list)


@dataclass
class CleanData:
    donations: pd.DataFrame
    campaigns: pd.DataFrame
    campaign_sdg: pd.DataFrame
    sdgs: pd.DataFrame
    categories: pd.DataFrame
    quarantine: pd.DataFrame
    issues: list[Issue]
    donor_id_scope: str


def blank_to_na(series: pd.Series) -> pd.Series:
    text = series.str.strip()
    return text.mask(text.isin(rules()["source"]["null_tokens"]))


def yes_no(series: pd.Series) -> pd.Series:
    """The source mixes Spanish SI, English YES, NO, and matcher names for "yes"."""
    return series.str.strip().str.upper().ne("NO") & blank_to_na(series).notna()


def classify_donor_id_scope(users: pd.Series, anonymous_code: int = 0) -> str:
    """Decide whether the donor code identifies a person across the file.

    "run_length_token" means the code rises by exactly one each time the user
    changes between neighbouring rows and never returns to an earlier value.
    Such a code cannot link two separate gifts by one person, so retention,
    cohorts and RFM must not be computed from it.
    """
    codes = users[users != anonymous_code].to_numpy()
    if codes.size < 2:
        return "unknown"
    steps = np.diff(codes)
    return "run_length_token" if np.isin(steps, (0, 1)).all() else "persistent"


def flag_outliers(amounts: pd.Series, multiplier: float) -> pd.Series:
    """Tukey fence on log amounts, because gifts are strongly right-skewed."""
    logs = np.log(amounts.where(amounts > 0))
    q1, q3 = logs.quantile([0.25, 0.75])
    return (logs > q3 + multiplier * (q3 - q1)).fillna(False)


def gift_band_key(amounts: pd.Series) -> pd.Series:
    bands = sorted(rules()["gift_bands"], key=lambda b: b["min"])
    edges = [b["min"] for b in bands] + [np.inf]
    return pd.cut(amounts, edges, right=False, labels=[b["key"] for b in bands]).astype("Int64")


def transform_campaigns(raw: pd.DataFrame, issues: list[Issue]) -> tuple[pd.DataFrame, pd.DataFrame]:
    labels = rules()["labels"]
    text = raw.apply(blank_to_na)

    def number(column: str) -> pd.Series:
        return pd.to_numeric(text[column], errors="coerce")

    out = pd.DataFrame(
        {
            "project_id": raw["PROJECT ID"].str.strip(),
            "campaign_name": text["NAME"],
            "url": text["URL"],
            "funding_type_code": text["FUNDING TYPE"],
            "category_key": number("SC ID").astype("Int64"),
            "matchfunding_call": text["MATCHFUNDING CALL"].replace("NO", np.nan),
            "language": text["LANG"].map(labels["language"]).fillna(text["LANG"]),
            "legal_type": text["LEGAL TYPE"].map(labels["legal_type"]).fillna("Not stated"),
            "location": text["LOCATION"],
            "published_date": pd.to_datetime(text["PUBLISHED"], errors="coerce"),
            "finished_date": pd.to_datetime(text["FINISHED"], errors="coerce"),
            "goal_reached_date": pd.to_datetime(text["REACH DATE"], errors="coerce"),
            "is_successful": text["STATUS"].eq("funded"),
            "min_goal": number("MINCOST"),
            "max_goal": number("MAXCOST"),
            "published_amount": number("AMOUNT"),
            "backers": number("BACKERS").astype("Int64"),
            "new_backers": number("NEW BACKERS").astype("Int64"),
            "returning_backers": number("MULTIBACKERS").astype("Int64"),
            "published_pct_reached": number("% REACHED"),
            "days_to_goal": number("DAYS TO REACH").astype("Int64"),
            "rewards_offered": number("NUM REWARDS OFFERED").astype("Int64"),
            "published_returned": number("AMOUNT RETURNED"),
            "published_reinvested": number("AMOUNT REINVESTED"),
            "published_matched": number("AMOUNT MATCHED"),
        }
    )
    if out["project_id"].duplicated().any():
        raise ValueError("campaign identifiers are not unique")
    out["duration_days"] = (out["finished_date"] - out["published_date"]).dt.days
    out = out.sort_values(["published_date", "project_id"]).reset_index(drop=True)
    out.insert(0, "campaign_key", range(1, len(out) + 1))

    # NEW + MULTI equals BACKERS wherever both exist, so one missing half can be
    # derived safely. When both are missing the split stays unknown.
    both = out["new_backers"].notna() & out["returning_backers"].notna()
    total = out["new_backers"] + out["returning_backers"]
    inconsistent = both & total.ne(out["backers"])
    if inconsistent.any():
        issues.append(Issue(
            "BACKER_SPLIT_MISMATCH", "error", "campaign",
            "New plus returning backers differ from total backers", "loaded, flagged",
            int(inconsistent.sum()), samples=out.loc[inconsistent, "project_id"].head(5).tolist(),
        ))  # fmt: skip
    only_new = out["new_backers"].notna() & out["returning_backers"].isna()
    derivable = only_new & out["new_backers"].le(out["backers"])
    out.loc[derivable, "returning_backers"] = out["backers"] - out["new_backers"]
    if derivable.any():
        issues.append(Issue(
            "BACKER_SPLIT_DERIVED", "info", "campaign",
            "Returning backers were blank and were derived as BACKERS minus NEW BACKERS",
            "derived", int(derivable.sum()),
        ))  # fmt: skip
    unknown = out["new_backers"].isna()
    out.loc[unknown, "returning_backers"] = pd.NA
    issues.append(Issue(
        "BACKER_SPLIT_MISSING", "warning", "campaign",
        "New/returning backer split is not published for campaigns that missed their goal; "
        "they are excluded from returning-backer metrics",
        "loaded with NULL split", int(unknown.sum()),
    ))  # fmt: skip

    below = out["is_successful"] & (out["published_amount"] < out["min_goal"])
    if below.any():
        issues.append(Issue(
            "FUNDED_BELOW_GOAL", "warning", "campaign",
            "Source status is 'funded' although the amount is below the minimum goal",
            "source status kept", int(below.sum()),
            samples=out.loc[below, "project_id"].tolist(),
        ))  # fmt: skip

    sdg = raw[["PROJECT ID", *[f"sdg_{i}" for i in range(1, 18)]]].melt(
        "PROJECT ID", var_name="sdg", value_name="flag"
    )
    blanks = sdg["flag"].str.strip().eq("")
    if blanks.any():
        issues.append(Issue(
            "SDG_FLAG_BLANK", "warning", "campaign",
            "SDG flag is blank; treated as not assigned", "treated as 0", int(blanks.sum()),
            samples=sdg.loc[blanks, "PROJECT ID"].tolist(),
        ))  # fmt: skip
    sdg = sdg[sdg["flag"].str.strip().eq("1")]
    bridge = pd.DataFrame(
        {
            "project_id": sdg["PROJECT ID"].str.strip(),
            "sdg_key": sdg["sdg"].str.removeprefix("sdg_").astype(int),
        }
    ).merge(out[["project_id", "campaign_key"]], on="project_id")
    bridge["allocation_weight"] = 1 / bridge.groupby("campaign_key")["sdg_key"].transform("size")
    return out, bridge[["campaign_key", "sdg_key", "allocation_weight"]]


def transform_donations(
    raw: pd.DataFrame, campaigns: pd.DataFrame, issues: list[Issue]
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    cfg = rules()
    users = pd.to_numeric(raw["D_USER"], errors="coerce").fillna(0).astype(int)
    out = pd.DataFrame(
        {
            "donation_key": raw["source_row"],
            "project_id": raw["PROJECT ID"].str.strip(),
            "donated_at": pd.to_datetime(
                raw["D_DATETIME"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
            ),
            "amount_eur": pd.to_numeric(raw["D_AMOUNT"], errors="coerce"),
            "status_code": raw["D_STATUS"].str.strip().map(cfg["donation_status"]),
            "donation_type": np.where(
                yes_no(raw["D_MATCHES"]), "institutional_match", "individual"
            ),
            "is_anonymous": users.eq(cfg["donor_identity"]["anonymous_code"]),
            "received_match": yes_no(raw["D_MATCHED"]),
            "reward_declined": yes_no(raw["REWARD RESIGN"]),
            "has_message": blank_to_na(raw["SUPPORT MSG"]).notna(),
        }
    )

    reasons = pd.Series("", index=out.index)
    checks = [
        ("INVALID_AMOUNT", out["amount_eur"].isna() | (out["amount_eur"] <= 0),
         "Amount is missing, not numeric, or not positive"),
        ("INVALID_DATETIME", out["donated_at"].isna(), "Timestamp cannot be parsed"),
        ("UNKNOWN_STATUS", out["status_code"].isna(), "Donation status is not in the mapping"),
        ("ORPHAN_CAMPAIGN", ~out["project_id"].isin(campaigns["project_id"]),
         "Donation refers to a project that is missing from the campaign table"),
    ]  # fmt: skip
    for code, mask, description in checks:
        mask = mask & reasons.eq("")
        reasons[mask] = code
        if mask.any():
            issues.append(Issue(
                code, "error", "donation", description, "quarantined", int(mask.sum()),
                float(out.loc[mask, "amount_eur"].fillna(0).sum()),
                out.loc[mask, "project_id"].value_counts().head(5).index.tolist(),
            ))  # fmt: skip
    rejected = reasons.ne("")
    quarantine = out[rejected].assign(reason=reasons[rejected])
    clean = out[~rejected].copy()

    # Identical gifts are legitimate (several people give EUR 20 in the same
    # second at launch), so repeats are flagged and kept.
    natural_key = ["PROJECT ID", "D_AMOUNT", "D_USER", "D_DATETIME", "D_MATCHES"]
    clean["is_duplicate_candidate"] = raw.loc[clean.index].duplicated(natural_key, keep=False)
    clean["is_outlier"] = flag_outliers(clean["amount_eur"], cfg["outliers"]["multiplier"])
    clean["gift_band_key"] = gift_band_key(clean["amount_eur"])
    clean = clean.merge(
        campaigns[["project_id", "campaign_key", "published_date", "finished_date", "is_successful"]],
        on="project_id", how="left", validate="many_to_one",
    )  # fmt: skip

    def warn(code: str, severity: str, mask: pd.Series, description: str) -> None:
        if mask.any():
            issues.append(Issue(
                code, severity, "donation", description, "loaded, flagged", int(mask.sum()),
                float(clean.loc[mask, "amount_eur"].sum()),
                clean.loc[mask, "project_id"].value_counts().head(5).index.tolist(),
            ))  # fmt: skip

    warn("DUPLICATE_CANDIDATE", "warning", clean["is_duplicate_candidate"],
         "Same campaign, amount, donor code, timestamp and type as another row")  # fmt: skip
    warn("AMOUNT_OUTLIER", "info", clean["is_outlier"],
         "Gift is above the log-scale Tukey fence; genuine large gifts are expected")  # fmt: skip
    warn("BEFORE_LAUNCH", "warning", clean["donated_at"] < clean["published_date"],
         "Donation is dated before the campaign's published date")  # fmt: skip
    after = clean["donated_at"] >= clean["finished_date"] + pd.Timedelta(days=1)
    warn("AFTER_CLOSE", "warning", after, "Donation is dated after the campaign closed")
    warn("STATUS_CONFLICT", "warning",
         clean["is_successful"] & clean["status_code"].ne("collected"),
         "Money was returned although the campaign succeeded")  # fmt: skip

    scope = classify_donor_id_scope(users, cfg["donor_identity"]["anonymous_code"])
    if scope != "persistent":
        issues.append(Issue(
            "DONOR_ID_NOT_PERSISTENT", "error", "donation",
            "D_USER numbers runs of consecutive rows, not people. One person gets a new code "
            "each time another donor gives in between, so donors cannot be linked across gifts. "
            "Retention, cohort, reactivation and RFM metrics per donor are reported as N/A.",
            "donor-level metrics blocked", int(users.ne(0).sum()),
        ))  # fmt: skip
    anonymous = clean["is_anonymous"] & clean["donation_type"].eq("individual")
    warn("ANONYMOUS_GIFT", "info", anonymous, "Donor chose to give anonymously (D_USER = 0)")
    drop = ["project_id", "published_date", "finished_date", "is_successful"]
    return clean.drop(columns=drop), quarantine, scope


def transform(raw: RawData) -> CleanData:
    issues: list[Issue] = []
    campaigns, bridge = transform_campaigns(raw.campaigns, issues)
    donations, quarantine, scope = transform_donations(raw.donations, campaigns, issues)
    with_gifts = set(donations["campaign_key"])
    silent = campaigns[~campaigns["campaign_key"].isin(with_gifts)]
    if len(silent):
        issues.append(Issue(
            "CAMPAIGN_WITHOUT_DONATIONS", "warning", "campaign",
            "Campaign has no donation rows in the source", "loaded", len(silent),
            float(silent["published_amount"].sum()), silent["project_id"].tolist(),
        ))  # fmt: skip
    labels = rules()["labels"]
    sdgs = pd.DataFrame(
        {
            "sdg_key": raw.sdgs["SDG ID"].astype(int),
            "sdg_name": raw.sdgs["SDG ID"].astype(int).map(labels["sdg"]),
            "full_title": raw.sdgs["SDG TITLE"].str.strip(),
            "url": raw.sdgs["SDG URL"].str.strip(),
        }
    )
    categories = pd.DataFrame(
        {
            "category_key": raw.categories["SC ID"].astype(int),
            "category_name": raw.categories["SC ID"].astype(int).map(labels["category"]),
            "source_title": raw.categories["SC TITLE"].str.strip(),
        }
    )
    return CleanData(donations, campaigns, bridge, sdgs, categories, quarantine, issues, scope)
