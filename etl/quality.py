"""Column profiling, control-total reconciliation and the data quality report."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pandas as pd

from etl.config import ROOT, rules
from etl.extract import RawData
from etl.transform import CleanData


def profile_columns(raw: RawData) -> pd.DataFrame:
    tokens = rules()["source"]["null_tokens"]
    rows = []
    for table, frame in (("donations", raw.donations), ("campaigns", raw.campaigns)):
        for column in frame.columns.drop("source_row", errors="ignore"):
            values = frame[column].str.strip()
            missing = values.isin(tokens)
            if column == "GOAL":  # the source fills most of this column with a bare "N"
                missing |= values.str.upper().eq("N")
            rows.append(
                {
                    "source_table": table,
                    "column_name": column,
                    "row_count": len(values),
                    "missing_count": int(missing.sum()),
                    "distinct_count": int(values[~missing].nunique()),
                }
            )
    return pd.DataFrame(rows)


def reconcile(raw: RawData, clean: CleanData) -> pd.DataFrame:
    """Compare what will be loaded with the source and with the published totals."""
    control = rules()["control_totals"]
    gifts, camps = clean.donations, clean.campaigns
    raw_amount = float(pd.to_numeric(raw.donations["D_AMOUNT"]).sum())
    loaded_amount = float(gifts["amount_eur"].sum())
    published = float(camps["published_amount"].sum())
    per_campaign = gifts.groupby("campaign_key")["amount_eur"].sum()
    has_gifts = camps["campaign_key"].isin(per_campaign.index)
    with_gifts = camps[has_gifts].set_index("campaign_key")
    silent_amount = float(camps.loc[~has_gifts, "published_amount"].sum())
    mismatched = (with_gifts["published_amount"] - per_campaign).abs().gt(0.005).sum()

    def total(mask: pd.Series) -> float:
        return float(gifts.loc[mask, "amount_eur"].sum())

    checks = [
        ("Donation rows: source = loaded + quarantined", len(raw.donations),
         len(gifts) + len(clean.quarantine), "No row is lost or created"),
        ("Donation amount: source = loaded + quarantined", raw_amount,
         loaded_amount + float(clean.quarantine["amount_eur"].sum()), "EUR"),
        ("Campaigns: published = loaded", control["campaigns"], len(camps), "Paper states 487"),
        ("Published total: paper = campaign table", control["published_amount_eur"], published,
         "Paper states EUR 3,497,502"),
        ("Backers: paper's 55,419 'donations' = SUM(BACKERS)", control["published_backers"],
         int(camps["backers"].sum()), "The paper's donation count is the sum of campaign backers"),
        ("Pledged: campaign table = donation rows + silent campaigns", published,
         loaded_amount + silent_amount, "EUR 5 belongs to a campaign without donation rows"),
        ("Campaigns whose donations differ from the published amount", 0, int(mismatched),
         f"Checked one by one for {len(with_gifts)} campaigns"),
        ("Institutional match: campaign table = donation rows",
         float(camps["published_matched"].sum()),
         total(gifts["donation_type"] == "institutional_match"), "EUR, all statuses"),
        ("Returned to bank: campaign table = donation rows",
         float(camps["published_returned"].sum()), total(gifts["status_code"] == "returned"), "EUR"),
        ("Returned to wallet: campaign table = donation rows",
         float(camps["published_reinvested"].sum()),
         total(gifts["status_code"] == "returned_to_wallet"), "EUR"),
    ]  # fmt: skip
    frame = pd.DataFrame(checks, columns=["check_name", "expected", "actual", "note"])
    frame["difference"] = frame["actual"] - frame["expected"]
    frame["passed"] = frame["difference"].abs() < 0.005
    return frame


def table(header: list[str], align: str, rows: list[list[str]]) -> list[str]:
    """Markdown table; align is a string of l and r, one per column."""
    marks = ["---:" if a == "r" else "---" for a in align]
    return ["| " + " | ".join(r) + " |" for r in [header, marks, *rows]] + [""]


def build_report(raw: RawData, clean: CleanData, profile: pd.DataFrame, checks: pd.DataFrame) -> dict:
    gifts = clean.donations
    individual = gifts[gifts["donation_type"] == "individual"]
    amounts = individual["amount_eur"]
    by_status = gifts.groupby("status_code")["amount_eur"].agg(["size", "sum"])
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "rows": {
            "donations_source": len(raw.donations),
            "donations_loaded": len(gifts),
            "donations_quarantined": len(clean.quarantine),
            "campaigns_source": len(raw.campaigns),
            "campaigns_loaded": len(clean.campaigns),
            "individual_gifts": len(individual),
            "institutional_matches": len(gifts) - len(individual),
        },
        "date_range": [str(gifts["donated_at"].min()), str(gifts["donated_at"].max())],
        "donor_id_scope": clean.donor_id_scope,
        "unique_identifiable_donors": None,
        "campaign_backers": int(clean.campaigns["backers"].sum()),
        "anonymous_gifts": int(individual["is_anonymous"].sum()),
        "status_distribution": {
            str(k): {"rows": int(v["size"]), "amount_eur": float(v["sum"])}
            for k, v in by_status.iterrows()
        },
        "individual_gift_amount": {
            "mean": round(float(amounts.mean()), 2),
            "max": float(amounts.max()),
            **{f"p{q}": float(amounts.quantile(q / 100)) for q in (25, 50, 75, 90, 99)},
        },
        "issues": [vars(i) for i in clean.issues],
        "reconciliation": json.loads(checks.to_json(orient="records")),
        "columns": json.loads(profile.to_json(orient="records")),
    }


def write_report(raw: RawData, clean: CleanData, profile: pd.DataFrame, checks: pd.DataFrame) -> None:
    """Write docs/DATA_QUALITY_REPORT.md and data/metadata/data_quality_report.json."""
    report = build_report(raw, clean, profile, checks)
    target = ROOT / "data" / "metadata" / "data_quality_report.json"
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")

    rows, gift = report["rows"], report["individual_gift_amount"]
    anonymous = report["anonymous_gifts"]
    missing = profile[profile["missing_count"] > 0].sort_values("missing_count", ascending=False)
    orphans = clean.quarantine["project_id"].nunique()
    summary = [
        ["Donation rows in the source", f"{rows['donations_source']:,}"],
        ["Donation rows loaded", f"{rows['donations_loaded']:,}"],
        ["Donation rows quarantined", f"{rows['donations_quarantined']:,}"],
        ["Campaigns loaded", f"{rows['campaigns_loaded']:,} of {rows['campaigns_source']:,}"],
        ["Individual gifts", f"{rows['individual_gifts']:,}"],
        ["Institutional match rows", f"{rows['institutional_matches']:,}"],
        ["Anonymous individual gifts",
         f"{anonymous:,} ({anonymous / rows['individual_gifts']:.1%})"],
        ["Unique identifiable donors", "**N/A**: the donor code does not identify people"],
        ["Campaign backers (unique within each campaign)", f"{report['campaign_backers']:,}"],
        ["First donation", report["date_range"][0]],
        ["Last donation", report["date_range"][1]],
        ["Individual gift: median / mean", f"€{gift['p50']:,.0f} / €{gift['mean']:,.2f}"],
        ["Individual gift: P90 / P99 / max",
         f"€{gift['p90']:,.0f} / €{gift['p99']:,.0f} / €{gift['max']:,.0f}"],
    ]  # fmt: skip
    lines = [
        "# Data Quality Report", "",
        "Generated by `python -m etl.pipeline`. Machine-readable copy: "
        "`data/metadata/data_quality_report.json`.", "",
        "## Summary", "", *table(["Item", "Value"], "lr", summary),
        "## Findings", "",
        *table(["Rule", "Severity", "Records", "Amount (EUR)", "What it means", "Action"], "llrrll", [
            [f"`{i.rule_code}`", i.severity, f"{i.record_count:,}",
             "" if i.amount_eur is None else f"{i.amount_eur:,.0f}", i.description, i.action]
            for i in clean.issues
        ]),
        "## Financial reconciliation", "",
        "The load stops if any of these checks fails.", "",
        *table(["Check", "Expected", "Actual", "Difference", "Result"], "lrrrl", [
            [r["check_name"], f"{r['expected']:,.0f}", f"{r['actual']:,.0f}",
             f"{r['difference']:,.0f}", "pass" if r["passed"] else "FAIL"]
            for r in report["reconciliation"]
        ]),
        "## Donation status", "",
        *table(["Status", "Rows", "Amount (EUR)"], "lrr", [
            [k, f"{v['rows']:,}", f"{v['amount_eur']:,.0f}"]
            for k, v in report["status_distribution"].items()
        ]),
        "## Missing values in the source", "", "Columns that are not listed are complete.", "",
        *table(["Table", "Column", "Missing", "Share"], "llrr", [
            [str(r.source_table), str(r.column_name), f"{r.missing_count:,}",
             f"{r.missing_count / r.row_count:.1%}"]
            for r in missing.itertuples()
        ]),
        "## Limitations", "",
        "- Donors cannot be linked across gifts or campaigns. See `LIMITATIONS.md`.",
        f"- {orphans} projects appear only in the donations file. Most of them launched between "
        "April and June 2019, after the campaign table was cut off. Their rows are kept in "
        "`data/quarantine/donations_rejected.csv`.",
        "- Top-ups by the institution `ahoracomparte` are not marked as matches in the source, "
        "so institutional matching is a lower bound.",
        "- Timestamps carry no time zone.", "",
    ]  # fmt: skip
    (ROOT / "docs" / "DATA_QUALITY_REPORT.md").write_text("\n".join(lines), "utf-8")
