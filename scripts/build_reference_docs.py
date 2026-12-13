"""Write docs/METRICS_GLOSSARY.md and docs/DATA_DICTIONARY.md from the code they describe.

python scripts/build_reference_docs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import Table, create_engine, inspect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from database.models import Base
from etl.config import settings
from semantic.catalog import load_catalog

STATUS = {
    "supported": "Calculated directly from the data.",
    "proxy": "The closest honest substitute. Read its limits before quoting it.",
    "unsupported": "Not in the data. FundLens explains why and never shows a number.",
}
# Meaning of columns whose name does not say it all.
NOTES = {
    "date_key": "yyyymmdd", "month_start": "First day of the month",
    "is_stable_window": "May 2017 to February 2019, when campaign coverage is complete",
    "source_code": "Funding type exactly as written in the source",
    "is_collected": "False when the money went back to the donor",
    "source_title": "Goteo's own title for the category",
    "full_title": "Official UN wording", "min_amount": "Inclusive lower bound of the band, EUR",
    "project_id": "Goteo's campaign identifier", "matchfunding_call": "Name of the match-funding call, if any",
    "legal_type": "Legal form of the organizer, 'Not stated' when blank",
    "location": "As typed by the organizer, not standardized",
    "published_date": "Launch day", "finished_date": "Day the campaign closed",
    "goal_reached_date": "Blank when the goal was not reached",
    "duration_days": "Result of Goteo's rules, not a choice made by the organizer",
    "is_successful": "Goteo's own status 'funded'", "min_goal": "Minimum goal, EUR. Decides success",
    "max_goal": "Optimum goal, EUR", "donation_key": "Line number in the source CSV",
    "amount_eur": "EUR, always above zero",
    "donation_type": "individual or institutional_match", "is_anonymous": "Source donor code 0",
    "received_match": "An institution matched this gift", "reward_declined": "The donor gave up the reward",
    "has_message": "A support message exists. Its text is not stored",
    "is_duplicate_candidate": "Same campaign, amount, donor code, second and type as another row. Kept",
    "is_outlier": "Above the Tukey fence on log amounts. Kept",
    "published_amount": "Total published by Goteo, used as a control total",
    "published_matched": "Matching published by Goteo", "published_returned": "Returns published by Goteo",
    "published_reinvested": "Returns kept in the donor's Goteo wallet",
    "published_pct_reached": "Percent of the minimum goal, as published",
    "backers": "Unique people within this campaign. Must not be read as unique across campaigns",
    "new_backers": "First-time Goteo members. Blank when Goteo did not publish the split",
    "returning_backers": "Members who were on Goteo before. Blank when not published",
    "days_to_goal": "Days from launch to the minimum goal",
    "allocation_weight": "1 divided by the campaign's number of SDGs",
    "source_fingerprint": "Hash of the raw files and rules. An unchanged hash skips the load",
    "samples": "Up to five affected campaigns", "gift_band_key": "Order of the bands, smallest first",
}  # fmt: skip


def glossary() -> str:
    metrics = list(load_catalog().values())
    out = [
        "# Metrics Glossary", "",
        "Generated from [semantic/metrics/metrics.yaml](../semantic/metrics/metrics.yaml) by "
        "`python scripts/build_reference_docs.py`. The API, the assistant and Power BI use the same file, "
        "so this page describes exactly what they calculate.", "",
        *[f"- **{k.capitalize()}**: {v}" for k, v in STATUS.items()], "",
        "| Metric | Status | Unit | Group |", "|---|---|---|---|",
        *[f"| [{m.name}](#{anchor(m.name)}) | {m.status} | {m.unit} | {m.group} |" for m in metrics], "",
    ]  # fmt: skip
    for m in metrics:
        out += [f"## {m.name}", "", m.definition, ""]
        if m.status == "unsupported":
            names = [load_catalog()[a].name for a in m.alternatives]
            out += [f"**Why it is not available.** {m.reason}", ""]
            out += [f"**Use instead.** {', '.join(names)}.", ""] if names else []
            continue
        facts = [("Status", m.status), ("Formula", m.formula), ("Denominator", m.denominator),
                 ("Filters", m.filters), ("Exclusions", m.exclusions), ("Time grain", m.time_grain),
                 ("Missing values", m.null_handling), ("Zero denominator", m.zero_handling),
                 ("Limits", m.limitations)]  # fmt: skip
        out += ["| | |", "|---|---|", *[f"| {k} | {clean(v)} |" for k, v in facts if v], "",
                f"```sql\n-- analytics.{m.view}\n{m.expression}\n```", "",
                f"```dax\n{m.name} =\n{(m.dax or '').strip()}\n```", ""]  # fmt: skip
    return "\n".join(out)


def anchor(name: str) -> str:
    return "".join(c for c in name.lower().replace(" ", "-") if c.isalnum() or c in "-_")


def clean(value: object) -> str:
    return " ".join(str(value).split()).replace("|", "\\|")


def erd(tables: list[Table]) -> list[str]:
    out = ["```mermaid", "erDiagram"]
    for table in tables:
        for key in table.foreign_keys:
            parent = key.column.table
            if parent in tables:
                link = (
                    "|o"
                    if table.name == "fact_campaign_performance" and parent.name == "dim_campaign"
                    else "}o"
                )
                out.append(
                    f"    {parent.name} ||--{'o|' if link == '|o' else 'o{'} {table.name} : {key.parent.name}"
                )
    for table in tables:
        out.append(f"    {table.name} {{")
        for column in table.columns:
            mark = " PK" if column.primary_key else " FK" if column.foreign_keys else ""
            kind = str(column.type).split("(")[0].lower().replace(" ", "_")
            out.append(f"        {kind} {column.name}{mark}")
        out.append("    }")
    return [*out, "```", ""]


def dictionary() -> str:
    tables = list(Base.metadata.sorted_tables)
    warehouse = [t for t in tables if t.schema == "warehouse"]
    docs = {m.class_.__table__: (m.class_.__doc__ or "") for m in Base.registry.mappers}
    out = [
        "# Data Dictionary", "",
        "Generated from [database/models](../database/models/__init__.py) and the live database by "
        "`python scripts/build_reference_docs.py`.", "",
        "| Schema | Contents | Who can read it |", "|---|---|---|",
        "| `warehouse` | Star schema: facts, dimensions, one bridge | Owner only |",
        "| `ops` | Load history, quality issues, reconciliation, metric definitions | Owner only |",
        "| `analytics` | Views for the API and the assistant | `fundlens_reader`, SELECT only |",
        "| `bi` | Views for Power BI | `fundlens_bi`, SELECT only |", "",
        "The source donor code is not stored in any schema, because it does not identify people "
        "(see [LIMITATIONS.md](LIMITATIONS.md)). Neither is the text of support messages.", "",
        "## Star schema", "", *erd(warehouse),
    ]  # fmt: skip
    for table in tables:
        out += [f"## {table.schema}.{table.name}", ""]
        doc = docs.get(table, "")
        if doc and not doc.startswith(f"{table.name}("):
            out += [" ".join(doc.split()), ""]
        out += ["| Column | Type | Null | Key | Notes |", "|---|---|---|---|---|"]
        for column in table.columns:
            keys = ["PK"] if column.primary_key else []
            keys += [f"→ {k.column.table.name}" for k in column.foreign_keys]
            out.append(
                f"| {column.name} | {str(column.type).lower()} | {'yes' if column.nullable else ''} "
                f"| {' '.join(keys)} | {NOTES.get(column.name, '')} |"
            )
        out.append("")
    out += ["## Views", "", "| View | Columns |", "|---|---|"]
    database = inspect(create_engine(settings.url()))
    for schema in ("analytics", "bi"):
        for view in sorted(database.get_view_names(schema)):
            columns = ", ".join(c["name"] for c in database.get_columns(view, schema))
            out.append(f"| `{schema}.{view}` | {columns} |")
    return "\n".join([*out, ""])


def main() -> None:
    for name, text in (("METRICS_GLOSSARY.md", glossary()), ("DATA_DICTIONARY.md", dictionary())):
        (ROOT / "docs" / name).write_text(text.rstrip() + "\n", "utf-8", newline="\n")
        print(name, len(text.splitlines()), "lines")


if __name__ == "__main__":
    main()
