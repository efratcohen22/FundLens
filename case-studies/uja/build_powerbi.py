"""Generate the separate UJA Power BI project (USD, public filings only).

    python case-studies/uja/build_powerbi.py

Open powerbi/UJA-Case-Study.pbip. The data is small, so it is embedded in the
Power Query steps: the project opens on any machine with no paths or logins.
It shares the theme and file writers of the Goteo project, and no data.
"""

from __future__ import annotations

import csv
import json
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from powerbi.build_model import M_TYPE, write, write_model
from powerbi.build_report import H, M, Page, W, is_true, lit, projection, props, write_report
from powerbi.model_spec import Col, Measure, Table

HERE = Path(__file__).parent
OUT = HERE / "powerbi"
NAME = "UJA-Case-Study"
MILLIONS, PERCENT, CENTS = '\\$#,0,,.0"M"', "0.0%", '0.0"¢"'
NOTICE = "Independent analysis of public filings. Not affiliated with or endorsed by UJA-Federation of New York. USD."

LINES = {  # line key -> (readable name, group). Order here is the order in the report.
    "annual_giving_unrestricted": ("Annual giving, unrestricted", "Giving"),
    "annual_giving_restricted": ("Annual giving, restricted", "Giving"),
    "special_giving_restricted": ("Special giving, restricted (includes Israel Emergency)", "Giving"),
    "israel_emergency": ("Of which Israel Emergency campaign", "Giving"),
    "endowment_contributions": ("Endowment contributions", "Giving"),
    "legacies_unrestricted": ("Legacies and bequests, unrestricted", "Giving"),
    "legacies_restricted": ("Legacies and bequests, restricted", "Giving"),
    "split_interest_unrestricted": ("Split-interest agreements, unrestricted", "Giving"),
    "split_interest_restricted": ("Split-interest agreements, restricted", "Giving"),
    "split_interest_change_unrestricted": ("Change in split-interest value, unrestricted", "Giving"),
    "split_interest_change_restricted": ("Change in split-interest value, restricted", "Giving"),
    "donated_goods": ("Donated goods and services", "Giving"),
    "uncollectible_unrestricted": ("Provision for uncollectible pledges, unrestricted", "Giving"),
    "uncollectible_restricted": ("Provision for uncollectible pledges, restricted", "Giving"),
    "event_revenue": ("Of which event and mission revenue", "Giving"),
    "event_costs": ("Event and mission costs", "Giving"),
    "related_unrestricted": ("From related organizations, unrestricted", "Related organizations"),
    "related_restricted": ("From related organizations, restricted", "Related organizations"),
    "contributions_unrestricted": ("Total contributions, unrestricted", "Totals"),
    "contributions_restricted": ("Total contributions, restricted", "Totals"),
    "grants": ("Grants", "Spending"),
    "other_program": ("Other program services", "Spending"),
    "program_total": ("Total program services", "Spending"),
    "fundraising": ("Fundraising", "Spending"),
    "management_general": ("Management and general", "Spending"),
    "total_expenses": ("Total expenses", "Spending"),
    "donor_designation": ("Changes of donor's designation", "Other changes"),
    "dissolution_distribution": ("Received from dissolved Gruss Funds", "Other changes"),
    "net_assets_begin": ("Net assets, beginning of year", "Net assets"),
    "net_assets_end": ("Net assets, end of year", "Net assets"),
}

AMOUNT = dict(hidden=True, fmt="#,0")
TABLES = [
    Table("Fiscal Year", "fiscal_year", "One row per fiscal year, July 1 to June 30.", [
        Col("fiscal_year", "Year Number", "int", hidden=True, fmt="0"),
        Col("label", "Fiscal Year", "text", sort_by="Year Number"),
        Col("has_audit", "Has Audited Detail", "bool", description="True for FY2022 to FY2025"),
    ]),
    Table("Form 990", "form_990", "Form 990 totals. One row per fiscal year.", [
        Col("fiscal_year", "Year Number", "int", hidden=True, fmt="0"),
        Col("total_revenue", "Total Revenue Amount", "money", **AMOUNT),
        Col("contributions", "Contributions Amount", "money", **AMOUNT),
        Col("total_expenses", "Total Expenses Amount", "money", **AMOUNT),
        Col("net_assets", "Net Assets Amount", "money", **AMOUNT),
        Col("source", "Retrieved From", "text"),
    ]),
    Table("Statement Line", "statement_line", "Lines read from the audited statements of activities.", [
        Col("line_key", "Line Key", "text", hidden=True),
        Col("line", "Line", "text", sort_by="Line Order"),
        Col("line_group", "Line Group", "text"),
        Col("line_order", "Line Order", "int", hidden=True),
    ]),
    Table("Audited Lines", "audited_lines", "One row per fiscal year, reporting entity and statement line.", [
        Col("fiscal_year", "Year Number", "int", hidden=True, fmt="0"),
        Col("scope", "Reporting Entity", "text",
            description="UJA-Federation is the organization itself. The consolidated total includes others."),
        Col("line_key", "Line Key", "text", hidden=True),
        Col("amount_usd", "Amount", "money", **AMOUNT),
        Col("document", "Document", "text", hidden=True),
        Col("pdf_page", "PDF Page", "int"),
    ]),
    Table("Filing", "documents", "Public documents used.", [
        Col("document", "Document", "text"),
        Col("url", "URL", "text", category="WebUrl"),
        Col("sha256", "SHA-256", "text"),
    ]),
]  # fmt: skip
RELATIONSHIPS = [
    ("Form 990", "Year Number", "Fiscal Year", "Year Number"),
    ("Audited Lines", "Year Number", "Fiscal Year", "Year Number"),
    ("Audited Lines", "Line Key", "Statement Line", "Line Key"),
    ("Audited Lines", "Document", "Filing", "Document"),
]


def audited(*keys: str) -> str:
    """Sum of statement lines for UJA-Federation itself, whatever entity is selected."""
    listed = ", ".join(f'"{k}"' for k in keys)
    return (
        "CALCULATE (\n    SUM ( 'Audited Lines'[Amount] ),\n"
        f"    'Statement Line'[Line Key] IN {{ {listed} }},\n"
        "    'Audited Lines'[Reporting Entity] = \"UJA-Federation\"\n)"
    )


def grants_of(entity: str) -> str:
    return (
        "CALCULATE (\n    SUM ( 'Audited Lines'[Amount] ),\n"
        "    'Statement Line'[Line Key] = \"grants\",\n"
        f"    'Audited Lines'[Reporting Entity] = \"{entity}\"\n)"
    )


def prior(measure: str) -> str:
    return (
        "VAR CurrentYear = MAX ( 'Fiscal Year'[Year Number] )\n"
        f"VAR CurrentValue = [{measure}]\n"
        f"VAR PriorValue = CALCULATE ( [{measure}], REMOVEFILTERS ( 'Fiscal Year' ), "
        "'Fiscal Year'[Year Number] = CurrentYear - 1 )\n"
        "RETURN IF ( HASONEVALUE ( 'Fiscal Year'[Year Number] ) && NOT ISBLANK ( CurrentValue ), "
        "DIVIDE ( CurrentValue - PriorValue, PriorValue ) )"
    )


F990, AUDIT = "Form 990", "Audited, UJA-Federation only"
MEASURES = [
    Measure("Contributions", "SUM ( 'Form 990'[Contributions Amount] )", MILLIONS, F990,
            "Form 990 contributions and grants received, including transfers from related organizations."),
    Measure("Total Revenue", "SUM ( 'Form 990'[Total Revenue Amount] )", MILLIONS, F990, "Form 990 total revenue."),
    Measure("Total Expenses", "SUM ( 'Form 990'[Total Expenses Amount] )", MILLIONS, F990,
            "Form 990 total functional expenses."),
    Measure("Surplus", "[Total Revenue] - [Total Expenses]", MILLIONS, F990, "Revenue minus expenses."),
    Measure("Net Assets",
            "CALCULATE (\n    SUM ( 'Form 990'[Net Assets Amount] ),\n"
            "    'Fiscal Year'[Year Number] = MAX ( 'Fiscal Year'[Year Number] )\n)",
            MILLIONS, F990, "Net assets at June 30 of the latest selected year. Balances are never summed over years."),
    Measure("Contributions Growth", prior("Contributions"), PERCENT, F990, "Change from the previous fiscal year."),
    Measure("Reported Contributions", audited("contributions_unrestricted", "contributions_restricted"),
            MILLIONS, AUDIT, "All contributions in the audited statements, with and without donor restrictions."),
    Measure("From Related Organizations", audited("related_unrestricted", "related_restricted"), MILLIONS, AUDIT,
            "Transfers from entities under common control, such as the Jewish Communal Fund."),
    Measure("Outside Contributions", "[Reported Contributions] - [From Related Organizations]", MILLIONS, AUDIT,
            "Contributions from donors outside the group."),
    Measure("Israel Emergency", audited("israel_emergency"), MILLIONS, AUDIT,
            "Israel Emergency campaign, before the provision for uncollectible pledges."),
    Measure("Underlying Giving", "[Outside Contributions] - [Israel Emergency]", MILLIONS, AUDIT,
            "Outside contributions without the emergency campaign. Slightly understated, see Israel Emergency."),
    Measure("Underlying Growth", prior("Underlying Giving"), PERCENT, AUDIT, "Change from the previous fiscal year."),
    Measure("Annual Giving", audited("annual_giving_unrestricted", "annual_giving_restricted"), MILLIONS, AUDIT,
            "Annual campaign, before event costs and uncollectible pledges."),
    Measure("Bequests", audited("legacies_unrestricted", "legacies_restricted"), MILLIONS, AUDIT,
            "Legacies and bequests."),
    Measure("Grants", audited("grants"), MILLIONS, AUDIT, "Grants awarded by UJA-Federation itself."),
    Measure("Audited Expenses", audited("total_expenses"), MILLIONS, AUDIT,
            "Total expenses before transfers to related entities."),
    Measure("Program Share", f"DIVIDE (\n{audited('program_total')},\n[Audited Expenses]\n)", PERCENT, AUDIT,
            "Grants and other program services divided by total expenses."),
    Measure("Cents to Raise a Dollar", f"100 * DIVIDE (\n{audited('fundraising')},\n[Outside Contributions]\n)",
            CENTS, AUDIT, "Fundraising expense per dollar of outside contributions. Event costs are not included."),
    Measure("Cents Without Emergency", f"100 * DIVIDE (\n{audited('fundraising')},\n[Underlying Giving]\n)",
            CENTS, AUDIT, "The same cost per dollar of underlying giving."),
    Measure("Communal Fund Grants", grants_of("Jewish Communal Fund"), MILLIONS, "Consolidation",
            "Grants of the Jewish Communal Fund, a donor-advised fund sponsor inside the consolidated group."),
    Measure("Consolidated Grants", grants_of("Consolidated total"), MILLIONS, "Consolidation",
            "Grants of the whole consolidated group."),
    Measure("Line Amount",
            "VAR Entity = SELECTEDVALUE ( 'Audited Lines'[Reporting Entity], \"UJA-Federation\" )\nRETURN\n"
            "    CALCULATE ( SUM ( 'Audited Lines'[Amount] ), 'Audited Lines'[Reporting Entity] = Entity )",
            "\\$#,0,", AUDIT, "Any statement line, USD thousands. UJA-Federation unless one entity is selected."),
]  # fmt: skip


CARDS = ["Contributions", "Total Revenue", "Total Expenses", "Surplus", "Net Assets", "Outside Contributions",
         "Underlying Giving", "Grants", "Program Share", "Cents to Raise a Dollar"]  # fmt: skip
MEASURES += [  # cards show one year, never a sum over years
    Measure(f"Latest {m.name}",
            f"CALCULATE ( [{m.name}], 'Fiscal Year'[Year Number] = MAX ( 'Fiscal Year'[Year Number] ) )",
            m.fmt, "Cards", f"{m.name} in the latest selected fiscal year.")
    for m in list(MEASURES) if m.name in CARDS
]  # fmt: skip
MEASURES.append(Measure("Latest Year", "\"Figures for FY\" & MAX ( 'Fiscal Year'[Year Number] )", None, "Cards",
                        "The fiscal year shown on the cards."))  # fmt: skip


def rows() -> dict[str, list[list[object]]]:
    """Rows of every model table, in column order."""
    data: dict[str, list[dict]] = {}
    for name in ("form_990", "audited_lines", "documents"):
        with open(HERE / "data" / f"{name}.csv", encoding="utf-8", newline="") as file:
            data[name] = list(csv.DictReader(file))
    years = sorted({int(r["fiscal_year"]) for r in data["form_990"]})
    audit_years = {int(r["fiscal_year"]) for r in data["audited_lines"]}
    data["fiscal_year"] = [
        {"fiscal_year": y, "label": f"FY{y}", "has_audit": y in audit_years} for y in years
    ]
    data["statement_line"] = [
        {"line_key": k, "line": line, "line_group": group, "line_order": i}
        for i, (k, (line, group)) in enumerate(LINES.items(), 1)
    ]
    missing = {r["line_key"] for r in data["audited_lines"]} - set(LINES)
    if missing:
        raise ValueError(f"lines without a readable name: {missing}")

    def typed(col: Col, value: object) -> object:
        return int(float(str(value))) if col.type in ("int", "money") else value

    return {t.view: [[typed(c, r[c.source]) for c in t.columns] for r in data[t.view]] for t in TABLES}


def embedded_query(data: dict[str, list[list[object]]]) -> Callable[[Table], str]:
    def query(table: Table) -> str:
        literal = json.dumps(data[table.view], ensure_ascii=False).replace('"', '""')
        names = ", ".join(f'"{c.name}"' for c in table.columns)
        types = ", ".join(f'{{"{c.name}", {M_TYPE[c.type]}}}' for c in table.columns)
        return (
            f"let\n    // From case-studies/uja/data. Rebuild with build_powerbi.py.\n"
            f'    RawRows = Json.Document("{literal}"),\n'
            f"    Loaded = Table.FromRows(RawRows, {{{names}}}),\n"
            f'    Typed = Table.TransformColumnTypes(Loaded, {{{types}}}, "en-US")\nin\n    Typed'
        )

    return query


YEAR = "Fiscal Year.Fiscal Year"
BY_YEAR = ("Fiscal Year.Fiscal Year", "Ascending")


def only_audited() -> dict:
    """Visual filter: fiscal years with audited detail."""
    return is_true("Fiscal Year.Has Audited Detail")


def year_card(page: Page) -> None:
    """Says which fiscal year the cards below it describe."""
    page.add("card", W - M - 200, 70, 200, 58, roles={"Values": [projection("[Latest Year]")]},
             objects={"labels": props(fontSize=lit(12)), "categoryLabels": props(show=lit(False))},
             alt="Fiscal year shown on the cards")  # fmt: skip


def pages() -> list[Page]:
    brand, full = "UJA case study", W - 2 * M
    half = (full - 12) / 2

    p1 = Page("Fifteen Years", "uja/long-run")
    p1.header(NOTICE, brand)
    p1.slicer("Fiscal Year.Fiscal Year", M, 70, 220, 58, "Fiscal year")
    p1.text(M + 232, 70, full - 232 - 212, 60,
            "Contributions doubled in fiscal 2024 during the Israel Emergency campaign. "
            "Fiscal 2025 fell back, but stayed above every year before 2024.", 10, bold=False)  # fmt: skip
    year_card(p1)
    p1.cards([("[Latest Contributions]", "Contributions"), ("[Latest Total Revenue]", "Total revenue"),
              ("[Latest Total Expenses]", "Total expenses"), ("[Latest Surplus]", "Revenue minus expenses"),
              ("[Latest Net Assets]", "Net assets")])  # fmt: skip
    p1.chart("clusteredColumnChart", M, 228, full, 230, "Form 990 contributions by fiscal year", YEAR,
             [("[Contributions]", "Contributions")], labels=True, raw_units=True, sort=BY_YEAR)  # fmt: skip
    p1.chart("lineChart", M, 470, half, H - 470 - 18, "Revenue and expenses", YEAR,
             [("[Total Revenue]", "Total revenue"), ("[Total Expenses]", "Total expenses")], sort=BY_YEAR, raw_units=True)  # fmt: skip
    p1.table(M + half + 12, 470, half, H - 470 - 18, "Yearly detail",
             [(YEAR, "Year"), ("[Contributions]", "Contributions"), ("[Contributions Growth]", "Growth"),
              ("[Surplus]", "Surplus"), ("[Net Assets]", "Net assets")],
             sort=("Fiscal Year.Fiscal Year", "Descending"))  # fmt: skip

    p2 = Page("Giving and Spending", "uja/audited")
    p2.header(NOTICE, brand)
    p2.slicer("Fiscal Year.Fiscal Year", M, 70, 220, 58, "Fiscal year")
    p2.text(M + 232, 70, full - 232 - 212, 60,
            "Audited statements, UJA-Federation column only. Without the emergency campaign, giving dipped in "
            "fiscal 2024 and grew in fiscal 2025.", 10, bold=False)  # fmt: skip
    year_card(p2)
    p2.cards([("[Latest Outside Contributions]", "Outside contributions"), ("[Latest Underlying Giving]", "Without emergency"),
              ("[Latest Grants]", "Grants awarded"), ("[Latest Program Share]", "Program share of expenses"),
              ("[Latest Cents to Raise a Dollar]", "Cost to raise a dollar")])  # fmt: skip
    audit_filter = [only_audited()]
    p2.chart("columnChart", M, 228, half, 236, "Outside contributions", YEAR,
             [("[Underlying Giving]", "All other giving"), ("[Israel Emergency]", "Israel Emergency campaign")],
             labels=True, raw_units=True, sort=BY_YEAR, filters=audit_filter)  # fmt: skip
    p2.chart("clusteredColumnChart", M + half + 12, 228, half, 236, "US cents spent to raise a dollar", YEAR,
             [("[Cents to Raise a Dollar]", "As reported"),
              ("[Cents Without Emergency]", "Without emergency campaign")],
             labels=True, raw_units=True, sort=BY_YEAR, filters=audit_filter)  # fmt: skip
    p2.chart("clusteredColumnChart", M, 476, half, H - 476 - 18, "Grants: UJA itself and the consolidated group",
             YEAR, [("[Grants]", "UJA-Federation"), ("[Consolidated Grants]", "Consolidated group")],
             labels=True, raw_units=True, sort=BY_YEAR, filters=audit_filter)  # fmt: skip
    p2.table(M + half + 12, 476, half, H - 476 - 18, "Giving by type",
             [(YEAR, "Year"), ("[Annual Giving]", "Annual giving"), ("[Bequests]", "Bequests"),
              ("[From Related Organizations]", "Related orgs"), ("[Underlying Growth]", "Underlying growth"),
              ("[Program Share]", "Program share")],
             sort=("Fiscal Year.Fiscal Year", "Descending"), filters=audit_filter)  # fmt: skip

    p3 = Page("Sources", "uja/sources")
    p3.header(NOTICE, brand)
    p3.slicer("Fiscal Year.Fiscal Year", M, 70, 220, 58, "Fiscal year")
    p3.slicer("Audited Lines.Reporting Entity", M + 232, 70, 260, 58, "Reporting entity")
    p3.add("pivotTable", M, 140, full * 0.6, H - 158, title="Audited statement lines, USD thousands",
           roles={"Rows": [projection("Statement Line.Line", active=True)], "Columns": [projection(YEAR, active=True)],
                  "Values": [projection("[Line Amount]")]},
           objects={"subTotals": props(rowSubtotals=lit(False), columnSubtotals=lit(False)),
                    "grid": props(rowPadding=lit(2))})  # fmt: skip
    x, w = M + full * 0.6 + 12, full * 0.4 - 12
    p3.table(x, 140, w, 230, "Documents", [("Filing.Document", "Document"), ("Filing.URL", "Link")])
    p3.text(x, 382, w, H - 400,
            "Form 990 figures come from the ProPublica Nonprofit Explorer for EIN 51-0172429. Audited figures are "
            "read from PDF pages 5 and 6 of each statement. The consolidated group includes the Jewish Communal "
            "Fund, whose donor-advised grants are several times larger than UJA's own, so every measure here uses "
            "the UJA-Federation column unless its name says otherwise. Contributions in both sources agree within "
            "$1 thousand after five known differences, listed in ANALYSIS.md.", 10, bold=False)  # fmt: skip
    return [p1, p2, p3]


def main() -> None:
    data = rows()
    write_model(OUT / f"{NAME}.SemanticModel", NAME, TABLES, RELATIONSHIPS, MEASURES, {},
                embedded_query(data), "uja/SemanticModel")  # fmt: skip
    write_report(OUT, NAME, pages(), "uja/Report")
    write(OUT / "measures.dax", "\n\n".join(f"// {m.description}\n{m.name} =\n{m.dax}" for m in MEASURES))
    print(f"{len(TABLES) + 1} tables, {len(MEASURES)} measures, {len(pages())} pages")


if __name__ == "__main__":
    main()
