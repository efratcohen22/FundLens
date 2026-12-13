"""Write the report pages as PBIR (one JSON file per page and visual)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from powerbi.build_model import MEASURES, SCHEMAS, guid, write, write_json

HERE = Path(__file__).parent
THEME_NAME = "FundLensTheme"
NAVY, SLATE, LINE, PAPER, GROUND = "#14233B", "#5B6B82", "#DDE3EA", "#FFFFFF", "#F6F8F8"
TEAL, BLUE, OCHRE, TEAL_LIGHT = "#008E7F", "#3F63B5", "#C77F12", "#E3F2F0"
W, H, M = 1280, 720, 24  # canvas and margin

THEME = {
    "name": THEME_NAME,
    "dataColors": [TEAL, BLUE, OCHRE, "#7A8797", "#7C4F9E", "#B5483A", "#4F7D3B", "#33506B"],
    "good": "#1E7F4F", "neutral": OCHRE, "bad": "#B3372B",
    "maximum": TEAL, "center": "#8CCBC4", "minimum": TEAL_LIGHT, "null": "#F0F2F4",
    "background": PAPER, "foreground": NAVY, "backgroundLight": GROUND,
    "foregroundNeutralSecondary": SLATE, "backgroundNeutral": LINE, "tableAccent": TEAL,
    "textClasses": {
        "callout": {"fontSize": 22, "fontFace": "Segoe UI Semibold", "color": NAVY},
        "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": NAVY},
        "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": NAVY},
        "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": SLATE},
    },
    "visualStyles": {"*": {"*": {
        "background": [{"show": True, "color": {"solid": {"color": PAPER}}, "transparency": 0}],
        "border": [{"show": True, "color": {"solid": {"color": LINE}}, "radius": 4}],
        "title": [{"show": True, "fontColor": {"solid": {"color": NAVY}}, "fontSize": 11,
                   "fontFamily": "Segoe UI Semibold", "titleWrap": True}],
        "visualHeader": [{"show": True}],
        "dropShadow": [{"show": False}],
        "categoryAxis": [{"gridlineShow": False, "showAxisTitle": False}],
        "valueAxis": [{"gridlineColor": {"solid": {"color": "#EBEFF3"}}, "showAxisTitle": False}],
    }}, "page": {"*": {
        "background": [{"color": {"solid": {"color": GROUND}}, "transparency": 0}],
        "outspace": [{"color": {"solid": {"color": GROUND}}, "transparency": 0}],
    }}},
}  # fmt: skip


# ---------------------------------------------------------------- expressions
def lit(value: Any) -> dict:
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, (int, float)):
        text = f"{value}D"
    else:
        text = "'" + str(value).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": text}}}


def integer(value: int) -> dict:
    return {"expr": {"Literal": {"Value": f"{value}L"}}}


def color(value: str) -> dict:
    return {"solid": {"color": lit(value)}}


def props(**values: Any) -> list[dict]:
    return [{"properties": values}]


def field(ref: str) -> dict:
    """'[Measure]' or 'Table.Column'."""
    if ref.startswith("["):
        source, name, kind = MEASURES, ref[1:-1], "Measure"
    else:
        source, name = ref.split(".", 1)
        kind = "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": source}}, "Property": name}}


def projection(ref: str, label: str | None = None, active: bool = False) -> dict:
    name = ref[1:-1] if ref.startswith("[") else ref.split(".", 1)[1]
    table = MEASURES if ref.startswith("[") else ref.split(".", 1)[0]
    item = {"field": field(ref), "queryRef": f"{table}.{name}", "nativeQueryRef": name}
    if label:
        item["displayName"] = label
    if active:
        item["active"] = True
    return item


class Page:
    def __init__(self, title: str, key: str, width: int = W, height: int = H) -> None:
        self.title, self.id = title, guid(f"page/{key}").replace("-", "")[:20]
        self.width, self.height = width, height
        self.visuals: list[dict] = []
        self.extra: dict[str, Any] = {}

    def add(self, kind: str, x: float, y: float, w: float, h: float, *,
            roles: dict[str, list[dict]] | None = None, title: str | dict | None = None,
            objects: dict | None = None, container: dict | None = None,
            sort: tuple[str, str] | None = None, filters: list[dict] | None = None,
            alt: str | None = None) -> dict:  # fmt: skip
        number = len(self.visuals) + 1
        name = guid(f"{self.id}/{number}").replace("-", "")[:20]
        visual: dict[str, Any] = {"visualType": kind}
        if roles:
            visual["query"] = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
            if sort:
                visual["query"]["sortDefinition"] = {
                    "sort": [{"field": field(sort[0]), "direction": sort[1]}]
                }
        if objects:
            visual["objects"] = objects
        chrome = dict(container or {})
        if title:
            text = title if isinstance(title, dict) else lit(title)
            chrome["title"] = props(show=lit(True), text=text)
        elif "title" not in chrome:
            chrome["title"] = props(show=lit(False))
        if alt or isinstance(title, str):
            chrome["general"] = props(altText=lit(alt or title))
        visual["visualContainerObjects"] = chrome
        visual["drillFilterOtherVisuals"] = True
        item = {
            "$schema": f"{SCHEMAS}/item/report/definition/visualContainer/2.0.0/schema.json",
            "name": name,
            "position": {"x": x, "y": y, "z": number * 1000, "width": w, "height": h,
                         "tabOrder": number * 1000},
            "visual": visual,
        }  # fmt: skip
        if filters:
            item["filterConfig"] = {"filters": filters}
        self.visuals.append(item)
        return item

    # ---------------------------------------------------------- building blocks
    def text(self, x: float, y: float, w: float, h: float, value: str, size: int = 18,
             bold: bool = True, tint: str = NAVY) -> None:  # fmt: skip
        run = {"value": value, "textStyle": {"fontFamily": "Segoe UI Semibold" if bold else "Segoe UI",
                                             "fontSize": f"{size}pt", "color": tint}}  # fmt: skip
        self.add("textbox", x, y, w, h,
                 objects={"general": [{"properties": {"paragraphs": [{"textRuns": [run]}]}}]},
                 container=PLAIN, alt=value)  # fmt: skip

    def header(self, subtitle: str, brand: str = "FundLens") -> None:
        self.text(M - 6, 2, 600, 46, f"{brand}  {self.title}", 16)
        self.text(M - 6, 36, 800, 34, subtitle, 9, bold=False, tint=SLATE)
        self.add(
            "pageNavigator",
            640,
            12,
            W - M - 640,
            34,
            container=PLAIN,
            alt="Page navigation",
            objects={"pages": props(showHiddenPages=lit(False), showTooltipPages=lit(False))},
        )

    def slicers(self) -> None:
        y, h = 70, 58
        self.slicer("Date.Date", M, y, 330, h, "Date range", "Between")
        self.slicer("Campaign.Funding Type", M + 342, y, 250, h, "Funding type")
        self.slicer("Campaign.Category", M + 604, y, 250, h, "Campaign category")
        self.slicer("Gift Band.Gift Band", M + 866, y, 220, h, "Gift size")
        self.add("actionButton", M + 1098, y + 12, W - 2 * M - 1098, 34,
                 objects={
                     "icon": props(show=lit(False)),
                     "text": [{"properties": {"show": lit(True)}},
                              {"properties": {"text": lit("Reset filters"), "fontColor": color(TEAL),
                                              "fontSize": lit(10)}, "selector": {"id": "default"}}],
                     "outline": [{"properties": {"show": lit(True)}},
                                 {"properties": {"lineColor": color(TEAL), "weight": lit(1)},
                                  "selector": {"id": "default"}}],
                 },
                 container={**PLAIN, "visualLink": props(show=lit(True), type=lit("ClearAllSlicers"))},
                 alt="Reset all filters")  # fmt: skip

    def slicer(self, ref: str, x: float, y: float, w: float, h: float, label: str,
               mode: str = "Dropdown") -> None:  # fmt: skip
        self.add("slicer", x, y, w, h, roles={"Values": [projection(ref, active=True)]},
                 objects={"data": props(mode=lit(mode)),
                          "header": props(show=lit(False))},
                 title=label)  # fmt: skip

    def cards(self, refs: list[tuple[str, str]], y: float = 138, h: float = 78) -> None:
        gap = 12
        width = (W - 2 * M - gap * (len(refs) - 1)) / len(refs)
        for i, (ref, label) in enumerate(refs):
            self.add("card", M + i * (width + gap), y, width, h,
                     roles={"Values": [projection(ref)]},
                     objects={"labels": props(fontSize=lit(20), color=color(NAVY), labelDisplayUnits=lit(1)),
                              "categoryLabels": props(show=lit(False))},
                     title=label)  # fmt: skip

    def chart(self, kind: str, x: float, y: float, w: float, h: float, title: str | dict,
              category: str, values: list[tuple[str, str]], *, series: str | None = None,
              labels: bool = False, sort: tuple[str, str] | None = None, legend: bool | None = None,
              filters: list[dict] | None = None, tooltip: str | None = None,
              thousands: bool = False, raw_units: bool = False, alt: str | None = None) -> None:  # fmt: skip
        roles = {"Category": [projection(category, active=True)],
                 "Y": [projection(r, n) for r, n in values]}  # fmt: skip
        if series:
            roles["Series"] = [projection(series)]
        show_legend = legend if legend is not None else bool(series or len(values) > 1)
        objects = {"legend": props(show=lit(show_legend), position=lit("Top")),
                   "labels": props(show=lit(labels))}  # fmt: skip
        if thousands:
            units = {"labelDisplayUnits": lit(1000), "labelPrecision": integer(0)}
            objects["labels"] = props(show=lit(labels), **units)
            objects["valueAxis"] = props(**units)
        if raw_units:  # the format string already scales, so switch automatic units off
            objects["labels"] = props(show=lit(labels), labelDisplayUnits=lit(1))
            objects["valueAxis"] = props(labelDisplayUnits=lit(1))
        if kind in ("clusteredBarChart", "clusteredColumnChart"):
            objects["categoryAxis"] = props(maxMarginFactor=integer(50))
        if kind == "lineChart":
            objects["lineStyles"] = props(strokeWidth=lit(2))
        container = {}
        if tooltip:
            container["visualTooltip"] = props(type=lit("Canvas"), section=lit(tooltip))
        self.add(kind, x, y, w, h, roles=roles, title=title, objects=objects, sort=sort,
                 filters=filters, container=container, alt=alt)  # fmt: skip

    def table(self, x: float, y: float, w: float, h: float, title: str,
              columns: list[tuple[str, str]], sort: tuple[str, str] | None = None,
              filters: list[dict] | None = None, bars: str | None = None,
              widths: dict[str, int] | None = None) -> None:  # fmt: skip
        objects: dict[str, Any] = {
            "total": props(totals=lit(False)),
            "grid": props(rowPadding=lit(3), gridHorizontalColor=color("#EBEFF3")),
            "columnHeaders": props(wordWrap=lit(True)),
            "values": props(wordWrap=lit(True)),
        }
        if bars:
            objects["columnFormatting"] = [{
                "properties": {"dataBars": {
                    "positiveColor": color("#9AD1CB"), "negativeColor": color("#E3B7B1"),
                    "axisColor": color(LINE), "reverseDirection": lit(False), "hideText": lit(False),
                }},
                "selector": {"metadata": f"{MEASURES}.{bars[1:-1]}"},
            }]  # fmt: skip
        if widths:
            objects["columnWidth"] = [
                {"properties": {"value": lit(v)}, "selector": {"metadata": k}} for k, v in widths.items()
            ]
        self.add("tableEx", x, y, w, h, title=title, objects=objects, sort=sort, filters=filters,
                 roles={"Values": [projection(r, n) for r, n in columns]})  # fmt: skip


PLAIN = {"background": props(show=lit(False)), "border": props(show=lit(False)),
         "title": props(show=lit(False)), "visualHeader": props(show=lit(False))}  # fmt: skip


def top_n(ref: str, by: str, n: int) -> dict:
    """Visual-level Top N filter."""
    table, column = ref.split(".", 1)
    name = guid(f"topn/{ref}/{by}/{n}").replace("-", "")[:20]
    source = {"SourceRef": {"Source": "c"}}
    measure = {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": by[1:-1]}}
    column_expr = {"Column": {"Expression": source, "Property": column}}
    sub = {
        "Version": 2,
        "From": [{"Name": "c", "Entity": table, "Type": 0}, {"Name": "m", "Entity": MEASURES, "Type": 0}],
        "Select": [{**column_expr, "Name": "field"}],
        "OrderBy": [{"Direction": 2, "Expression": measure}],
        "Top": n,
    }
    return {
        "name": name, "field": field(ref), "type": "TopN",
        "filter": {
            "Version": 2,
            "From": [{"Name": "subquery", "Expression": {"Subquery": {"Query": sub}}, "Type": 2},
                     {"Name": "c", "Entity": table, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [column_expr],
                                            "Table": {"SourceRef": {"Source": "subquery"}}}}}],
        },
    }  # fmt: skip


def is_true(ref: str) -> dict:
    table, column = ref.split(".", 1)
    expression = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": column}}
    return {
        "name": guid(f"true/{ref}").replace("-", "")[:20], "field": field(ref), "type": "Categorical",
        "filter": {
            "Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [expression],
                                            "Values": [[{"Literal": {"Value": "true"}}]]}}}],
        },
    }  # fmt: skip


def above_zero(measure: str) -> dict:
    """Visual-level filter that hides categories where the measure is zero."""
    expression = {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": measure[1:-1]}}
    return {
        "name": guid(f"positive/{measure}").replace("-", "")[:20], "field": field(measure), "type": "Advanced",
        "filter": {
            "Version": 2, "From": [{"Name": "m", "Entity": MEASURES, "Type": 0}],
            "Where": [{"Condition": {"Comparison": {
                "ComparisonKind": 1, "Left": expression, "Right": {"Literal": {"Value": "0L"}}}}}],
        },
    }  # fmt: skip


def heat(page: Page, x: float, y: float, w: float, h: float) -> None:
    """Cohort matrix. The colour is a single teal ramp, light to dark."""
    value = field("[Cohort Cumulative Share]")
    gradient = {"solid": {"color": {"expr": {"FillRule": {
        "Input": value,
        "FillRule": {"linearGradient2": {
            "min": {"color": {"Literal": {"Value": "'#EAF5F3'"}}},
            "max": {"color": {"Literal": {"Value": "'#4DB0A5'"}}},
            "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}},
        }},
    }}}}}  # fmt: skip
    selector = {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                "metadata": f"{MEASURES}.Cohort Cumulative Share"}  # fmt: skip
    page.add("pivotTable", x, y, w, h,
             title="Launch cohorts: share of final pledges raised, by weeks since launch",
             roles={"Rows": [projection("Launch Cohort.Launch Quarter", active=True)],
                    "Columns": [projection("Launch Cohort.Week", active=True)],
                    "Values": [projection("[Cohort Cumulative Share]", "Share")]},
             objects={"values": [{"properties": {"backColor": gradient}, "selector": selector}],
                      "subTotals": props(rowSubtotals=lit(False), columnSubtotals=lit(False)),
                      "grid": props(rowPadding=lit(2))})  # fmt: skip


def measure_title(name: str) -> dict:
    return {"expr": field(f"[{name}]")}


def build_pages() -> list[Page]:
    tip = Page("Campaign tooltip", "tooltip", 320, 200)
    tip.extra = {"type": "Tooltip", "visibility": "HiddenInViewMode",
                 "pageBinding": {"name": guid("bind/tooltip").replace("-", "")[:20], "type": "Tooltip"}}  # fmt: skip
    tip.add("multiRowCard", 0, 0, 320, 200, title=measure_title("Title Campaign"), alt="Campaign summary",
            roles={"Values": [projection("[Total Collected Funding]", "Collected"),
                              projection("[Campaign Goal Achievement]", "Of minimum goal"),
                              projection("[Campaign Backers]", "Backers"),
                              projection("[Returning Backer Share]", "Returning backers")]},
            objects={"dataLabels": props(fontSize=lit(11)), "card": props(barShow=lit(False))})  # fmt: skip

    # ------------------------------------------------------------- 1 executive
    p1 = Page("Executive Overview", "executive")
    p1.header("Goteo crowdfunding, 487 campaigns, February 2017 to June 2019, EUR")
    p1.slicers()
    p1.cards([("[Total Collected Funding]", "Total collected funding"),
              ("[Total Donations]", "Total donations"), ("[Average Donation Amount]", "Average donation"),
              ("[Campaign Success Rate]", "Campaign success rate"),
              ("[Returning Backer Share]", "Returning backer share"),
              ("[Funding Growth Rate]", "Growth, May-Feb vs prior year"),
              ("[Donor Retention]", "Donor retention (no person ID)")])  # fmt: skip
    p1.chart("columnChart", M, 228, 760, 212, measure_title("Title Funding Trend"), "Date.Year Month",
             [("[Individual Contributions]", "Individuals"),
              ("[Institutional Matching Contributions]", "Institutional matching")],
             sort=("Date.Year Month", "Ascending"), thousands=True, alt="Collected funding by month, stacked by source")  # fmt: skip
    p1.chart("clusteredBarChart", M + 772, 228, 460, 468, "Ten largest campaigns by collected funding",
             "Campaign.Campaign Name", [("[Total Collected Funding]", "Collected")], labels=True, thousands=True,
             sort=("[Total Collected Funding]", "Descending"), tooltip=tip.id,
             filters=[top_n("Campaign.Campaign Name", "[Total Collected Funding]", 10)])  # fmt: skip
    p1.chart("clusteredBarChart", M, 452, 374, 244, "Collected funding by category",
             "Campaign.Category", [("[Total Collected Funding]", "Collected")], labels=True, thousands=True,
             sort=("[Total Collected Funding]", "Descending"))  # fmt: skip
    p1.add("card", M + 386, 452, 374, 116, title="Summary", roles={"Values": [projection("[Executive Summary]")]},
           objects={"labels": props(fontSize=lit(10), color=color(NAVY)),
                    "categoryLabels": props(show=lit(False)), "wordWrap": props(show=lit(True))})  # fmt: skip
    p1.chart("clusteredColumnChart", M + 386, 580, 374, 116, "Growth on the same month last year",
             "Date.Year Month", [("[Monthly Growth vs Last Year]", "Growth")],
             sort=("Date.Year Month", "Ascending"), filters=[is_true("Date.Is Stable Window")])  # fmt: skip

    # ---------------------------------------------------------------- 2 donors
    p2 = Page("Donor Intelligence", "donors")
    p2.header("Backers as reported by Goteo. Donors cannot be followed over time, so retention is N/A.")
    p2.slicers()
    p2.cards([("[Campaign Backers]", "Campaign backers"), ("[New Backers]", "New backers"),
              ("[Returning Backers]", "Returning backers"), ("[Gifts per Backer]", "Gifts per backer"),
              ("[Median Donation Amount]", "Median donation"),
              ("[Anonymous Donation Share]", "Anonymous gifts"),
              ("[Top 10% Gift Concentration]", "Money from top 10% of gifts")])  # fmt: skip
    p2.chart("columnChart", M, 228, 660, 226, "New and returning backers by campaign launch month",
             "Date.Year Month", [("[New Backers]", "New"), ("[Returning Backers]", "Returning")],
             sort=("Date.Year Month", "Ascending"), filters=[above_zero("[Campaign Backers]")])  # fmt: skip
    p2.chart("lineChart", M + 672, 228, 560, 226, "Returning backer share by launch month",
             "Date.Year Month", [("[Returning Backer Share]", "Returning share")],
             sort=("Date.Year Month", "Ascending"), filters=[is_true("Date.Is Stable Window")])  # fmt: skip
    heat(p2, M, 466, 730, 230)
    p2.chart("clusteredColumnChart", M + 742, 466, 490, 230, "Gift-size segments: share of gifts and of money",
             "Gift Band.Gift Band", [("[Share of Gifts]", "Gifts"), ("[Share of Money]", "Money")],
             labels=True, sort=("Gift Band.Gift Band", "Ascending"))  # fmt: skip

    # ------------------------------------------------------------- 3 campaigns
    p3 = Page("Campaign Performance", "campaigns")
    p3.header("Campaigns are dated by launch. Right-click a campaign to drill through to its detail page.")
    p3.slicers()
    p3.cards([("[Campaigns Launched]", "Campaigns launched"),
              ("[Campaign Success Rate]", "Success rate"),
              ("[Campaign Goal Achievement]", "Pledged vs minimum goals"),
              ("[Average Days to Goal]", "Average days to goal"),
              ("[Matching Contribution Share]", "Matching share"),
              ("[Top 10 Campaign Share]", "Money in 10 largest campaigns"),
              ("[Refund Rate]", "Refund rate")])  # fmt: skip
    p3.table(M, 228, 650, 256, "Campaign ranking",
             [("[Campaign Funding Rank]", "#"), ("Campaign.Campaign Name", "Campaign"),
              ("Campaign.Category", "Category"), ("[Total Collected Funding]", "Collected"),
              ("[Minimum Goals]", "Goal"), ("[Campaign Goal Achievement]", "Of goal"),
              ("[Campaign Backers]", "Backers")],
             sort=("[Total Collected Funding]", "Descending"), bars="[Total Collected Funding]",
             widths={"Campaign.Campaign Name": 220, f"{MEASURES}.Campaign Funding Rank": 34})  # fmt: skip
    p3.chart("clusteredBarChart", M + 662, 228, 570, 256, "Success rate by category",
             "Campaign.Category", [("[Campaign Success Rate]", "Success rate")], labels=True,
             sort=("[Campaign Success Rate]", "Descending"))  # fmt: skip
    p3.table(M, 496, 520, 200, "Funding types compared",
             [("Campaign.Funding Type", "Funding type"), ("[Campaigns Launched]", "Campaigns"),
              ("[Campaign Success Rate]", "Success rate"), ("[Campaign Goal Achievement]", "Of goal"),
              ("[Collected per Campaign]", "Per campaign"),
              ("[Matching Contribution Share]", "Matching share")],
             sort=("[Campaigns Launched]", "Descending"),
             widths={"Campaign.Funding Type": 152, f"{MEASURES}.Campaigns Launched": 80,
                     f"{MEASURES}.Campaign Success Rate": 64, f"{MEASURES}.Campaign Goal Achievement": 56,
                     f"{MEASURES}.Collected per Campaign": 72, f"{MEASURES}.Matching Contribution Share": 68})  # fmt: skip
    p3.table(M + 532, 496, 700, 200, "Sustainable Development Goals",
             [("SDG.SDG Number", "No."), ("SDG.SDG", "Goal"), ("[SDG Campaigns]", "Campaigns"),
              ("[SDG Success Rate]", "Success rate"), ("[SDG Allocated Funding]", "Allocated funding")],
             sort=("[SDG Allocated Funding]", "Descending"), bars="[SDG Allocated Funding]",
             widths={"SDG.SDG": 270})  # fmt: skip

    # --------------------------------------------------------------- 4 quality
    p4 = Page("Data Quality Monitor", "quality")
    p4.header("Latest pipeline load. Filters on other pages do not change these figures.")
    p4.cards([("[Source Rows]", "Source donation rows"), ("[Loaded Rows]", "Loaded rows"),
              ("[Quarantined Rows]", "Quarantined rows"), ("[Checks Passed]", "Reconciliation checks passed"),
              ("[Average Completeness]", "Average column completeness"),
              ("[Anonymous Donation Share]", "Anonymous gifts"), ("[Last Load]", "Last load")], y=74)  # fmt: skip
    p4.table(M, 164, 760, 270, "Findings",
             [("Quality Issues.Severity", "Severity"), ("Quality Issues.Rule", "Rule"),
              ("Quality Issues.Records", "Records"), ("Quality Issues.Amount Affected", "EUR"),
              ("Quality Issues.Finding", "What it means"), ("Quality Issues.Action", "Action")],
             sort=("Quality Issues.Records", "Descending"),
             widths={"Quality Issues.Severity": 58, "Quality Issues.Rule": 200, "Quality Issues.Records": 58,
                     "Quality Issues.Amount Affected": 66, "Quality Issues.Finding": 220,
                     "Quality Issues.Action": 126})  # fmt: skip
    p4.table(M + 772, 164, 460, 270, "Financial reconciliation",
             [("Reconciliation.Check", "Check"), ("Reconciliation.Expected", "Expected"),
              ("Reconciliation.Actual", "Actual"), ("Reconciliation.Passed", "Passed")],
             widths={"Reconciliation.Check": 230})  # fmt: skip
    p4.chart("clusteredBarChart", M, 446, 400, 250, "Pledged money by donation status",
             "Donation Status.Donation Status", [("[Gross Pledged Funding]", "Pledged")], labels=True, thousands=True,
             sort=("[Gross Pledged Funding]", "Descending"))  # fmt: skip
    p4.table(M + 412, 446, 400, 250, "Source columns with missing values",
             [("Column Profile.Source Table", "Table"), ("Column Profile.Column", "Column"),
              ("Column Profile.Missing", "Missing"), ("Column Profile.Completeness", "Complete")],
             sort=("Column Profile.Completeness", "Ascending"))  # fmt: skip
    p4.table(M + 824, 446, 408, 250, "Pipeline runs",
             [("ETL Runs.Run", "Run"), ("ETL Runs.Started", "Started"), ("ETL Runs.Run Status", "Status"),
              ("ETL Runs.Rows Loaded", "Loaded"), ("ETL Runs.Seconds", "Seconds")],
             sort=("ETL Runs.Run", "Descending"))  # fmt: skip

    # ------------------------------------------------------- drill-through page
    p5 = Page("Campaign Detail", "detail")
    filter_name = guid("filter/drill").replace("-", "")[:20]
    p5.extra = {
        "type": "Drillthrough", "visibility": "HiddenInViewMode",
        "filterConfig": {"filters": [{"name": filter_name, "field": field("Campaign.Campaign Name"),
                                      "type": "Categorical", "howCreated": "Drillthrough"}]},
        "pageBinding": {"name": guid("bind/detail").replace("-", "")[:20], "type": "Drillthrough",
                        "parameters": [{"name": "Param_Campaign", "boundFilter": filter_name,
                                        "fieldExpr": field("Campaign.Campaign Name")}]},
    }  # fmt: skip
    p5.add("actionButton", M, 14, 34, 34, container={**PLAIN, "visualLink": props(show=lit(True), type=lit("Back"))},
           objects={"icon": [{"properties": {"shapeType": lit("back")}, "selector": {"id": "default"}}]}, alt="Back")  # fmt: skip
    p5.add("card", M + 46, 8, W - 2 * M - 46, 50, roles={"Values": [projection("[Title Campaign]")]},
           objects={"labels": props(fontSize=lit(18), color=color(NAVY)),
                    "categoryLabels": props(show=lit(False))}, container=PLAIN, alt="Campaign name")  # fmt: skip
    p5.cards([("[Total Collected Funding]", "Collected"), ("[Minimum Goals]", "Minimum goal"),
              ("[Campaign Goal Achievement]", "Pledged vs goal"), ("[Campaign Backers]", "Backers"),
              ("[Returning Backer Share]", "Returning backers"), ("[Average Donation Amount]", "Average gift")],
             y=70)  # fmt: skip
    p5.chart("columnChart", M, 160, 800, 300, "Collected funding by day", "Date.Date",
             [("[Individual Contributions]", "Individuals"),
              ("[Institutional Matching Contributions]", "Institutional matching")],
             sort=("Date.Date", "Ascending"))  # fmt: skip
    p5.chart("clusteredBarChart", M + 812, 160, 420, 300, "Gifts by size", "Gift Band.Gift Band",
             [("[Total Donations]", "Gifts")], labels=True, sort=("Gift Band.Gift Band", "Ascending"))  # fmt: skip
    p5.table(M, 472, W - 2 * M, 224, "Attributes",
             [("Campaign.Category", "Category"), ("Campaign.Funding Type", "Funding type"),
              ("Campaign.Organizer Type", "Organizer"), ("Campaign.Language", "Language"),
              ("Campaign.Launch Date", "Launch"), ("Campaign.End Date", "End"),
              ("Campaign.Duration Days", "Days"), ("Campaign.Is Successful", "Funded"),
              ("Campaign.Campaign URL", "Page")])  # fmt: skip
    return [p1, p2, p3, p4, p5, tip]


def write_report(root: Path, name: str, pages: list[Page], logical_id: str = "Report") -> None:
    """Write one report folder and the .pbip file that opens it."""
    report = root / f"{name}.Report"
    definition = report / "definition"
    shutil.rmtree(definition / "pages", ignore_errors=True)
    resources = report / "StaticResources" / "RegisteredResources"
    write_json(resources / f"{THEME_NAME}.json", THEME)
    write_json(report / "definition.pbir", {
        "$schema": f"{SCHEMAS}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{name}.SemanticModel"}},
    })  # fmt: skip
    write_json(report / ".platform", {
        "$schema": f"{SCHEMAS}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": name},
        "config": {"version": "2.0", "logicalId": guid(logical_id)},
    })  # fmt: skip
    write_json(definition / "version.json", {
        "$schema": f"{SCHEMAS}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0",
    })  # fmt: skip
    write_json(definition / "report.json", {
        "$schema": f"{SCHEMAS}/item/report/definition/report/2.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": f"{THEME_NAME}.json", "reportVersionAtImport": "5.61",
                                            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [
            {"name": f"{THEME_NAME}.json", "path": f"{THEME_NAME}.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "useEnhancedTooltips": True,
                     "allowChangeFilterTypes": True},
    })  # fmt: skip
    write_json(definition / "pages" / "pages.json", {
        "$schema": f"{SCHEMAS}/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p.id for p in pages], "activePageName": pages[0].id,
    })  # fmt: skip
    for page in pages:
        folder = definition / "pages" / page.id
        write_json(folder / "page.json", {
            "$schema": f"{SCHEMAS}/item/report/definition/page/2.0.0/schema.json",
            "name": page.id, "displayName": page.title, "displayOption": "FitToPage",
            "height": page.height, "width": page.width, **page.extra,
        })  # fmt: skip
        for visual in page.visuals:
            write_json(folder / "visuals" / visual["name"] / "visual.json", visual)
    write_json(root / f"{name}.pbip", {
        "$schema": f"{SCHEMAS}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
        "artifacts": [{"report": {"path": f"{name}.Report"}}], "settings": {"enableAutoRecovery": True},
    })  # fmt: skip


def build_report() -> None:
    write_json(HERE / "themes" / "FundLensTheme.json", THEME)
    write_report(HERE, "FundLens", build_pages())


def layout_summary() -> str:
    return json.dumps([{"page": p.title, "visuals": len(p.visuals)} for p in build_pages()])


__all__ = ["build_report", "layout_summary", "write"]
