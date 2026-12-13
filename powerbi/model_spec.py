"""What the Power BI semantic model contains. build_project.py turns this into TMDL.

Metric measures are not written here: they are read from the metric catalog, so
the DAX in Power BI and the SQL in PostgreSQL always come from the same entry.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from semantic.catalog import comparison_windows

EUR = "\\€#,0"
EUR2 = "\\€#,0.00"
INT = "#,0"
PCT = "0.0%"
FORMATS = {"eur": EUR, "eur2": EUR2, "count": INT, "percent": PCT, "number": "0.00"}


@dataclass
class Col:
    source: str
    name: str
    type: str  # int | money | number | text | date | datetime | bool
    hidden: bool = False
    sort_by: str | None = None
    fmt: str | None = None
    description: str = ""
    category: str | None = None


@dataclass
class Table:
    name: str
    view: str
    description: str
    columns: list[Col]
    hidden: bool = False
    is_date: bool = False
    hierarchies: dict[str, list[str]] = field(default_factory=dict)


TABLES = [
    Table(
        "Date", "dim_date", "Calendar, 2017-2019. One row per day.",
        [
            Col("date_key", "Date Key", "int", hidden=True),
            Col("full_date", "Date", "date", fmt="yyyy-mm-dd"),
            Col("year", "Year", "int", fmt="0"),
            Col("quarter", "Quarter Number", "int", hidden=True),
            Col("month", "Month Number", "int", hidden=True),
            Col("month_name", "Month Name", "text", sort_by="Month Number"),
            Col("month_start", "Month", "date", fmt="yyyy-mm-dd", description="First day of the month"),
            Col("year_month", "Year Month", "text"),
            Col("iso_weekday", "Weekday Number", "int", hidden=True),
            Col("weekday_name", "Weekday", "text", sort_by="Weekday Number"),
            Col("is_stable_window", "Is Stable Window", "bool",
                description="True where campaign coverage is complete, May 2017 to February 2019"),
        ],
        is_date=True,
        hierarchies={"Calendar": ["Year", "Quarter Number", "Month", "Date"]},
    ),
    Table(
        "Campaign", "dim_campaign", "One row per campaign: descriptive attributes.",
        [
            Col("campaign_key", "Campaign Key", "int", hidden=True),
            Col("campaign_name", "Campaign Name", "text", description="Original language"),
            Col("url", "Campaign URL", "text", category="WebUrl"),
            Col("funding_type", "Funding Type", "text"),
            Col("category_name", "Category", "text", description="Goteo social commitment"),
            Col("legal_type", "Organizer Type", "text"),
            Col("language", "Language", "text"),
            Col("published_date", "Launch Date", "date", fmt="yyyy-mm-dd"),
            Col("finished_date", "End Date", "date", fmt="yyyy-mm-dd"),
            Col("duration_days", "Duration Days", "int",
                description="About 40 days for one round. Funded campaigns get a second round."),
            Col("is_successful", "Is Successful", "bool"),
        ],
    ),
    Table(
        "Donation Status", "dim_donation_status", "What happened to the money.",
        [
            Col("status_key", "Status Key", "int", hidden=True),
            Col("status_name", "Donation Status", "text"),
            Col("is_collected", "Is Collected", "bool"),
        ],
    ),
    Table(
        "Gift Band", "dim_gift_band", "Gift-size segments set in config/business_rules.yaml.",
        [
            Col("gift_band_key", "Gift Band Key", "int", hidden=True),
            Col("gift_band", "Gift Band", "text", sort_by="Gift Band Key"),
            Col("min_amount", "Minimum Amount", "money", hidden=True, fmt=EUR),
        ],
    ),
    Table(
        "SDG", "dim_sdg", "UN Sustainable Development Goals.",
        [
            Col("sdg_key", "SDG Number", "int", fmt="0"),
            Col("sdg_name", "SDG", "text", sort_by="SDG Number"),
        ],
    ),
    Table(
        "Campaign SDG", "bridge_campaign_sdg",
        "Bridge between campaigns and SDGs. Weights add up to 1 per campaign.",
        [
            Col("campaign_key", "Campaign Key", "int"),
            Col("sdg_key", "SDG Number", "int"),
            Col("allocation_weight", "Allocation Weight", "number"),
        ],
        hidden=True,
    ),
    Table(
        "Donations", "fact_donations", "One row per transaction: a gift or an institutional match.",
        [
            Col("campaign_key", "Campaign Key", "int", hidden=True),
            Col("date_key", "Date Key", "int", hidden=True),
            Col("status_key", "Status Key", "int", hidden=True),
            Col("gift_band_key", "Gift Band Key", "int", hidden=True),
            Col("amount_eur", "Amount", "money", hidden=True, fmt=EUR2),
            Col("donation_type", "Donation Type", "text"),
            Col("is_anonymous", "Is Anonymous", "bool"),
            Col("received_match", "Received Match", "bool"),
        ],
    ),
    Table(
        "Campaign Results", "fact_campaign_performance",
        "One row per campaign: goal, backers and totals. Dated by launch.",
        [
            Col("campaign_key", "Campaign Key", "int", hidden=True),
            Col("published_date_key", "Launch Date Key", "int", hidden=True),
            Col("min_goal", "Minimum Goal", "money", hidden=True, fmt=EUR),
            Col("pledged_amount", "Pledged Amount", "money", hidden=True, fmt=EUR),
            Col("individual_gifts", "Individual Gifts", "int", hidden=True, fmt=INT),
            Col("backers", "Backers", "int", hidden=True, fmt=INT),
            Col("new_backers", "New Backers", "int", hidden=True, fmt=INT),
            Col("returning_backers", "Returning Backers", "int", hidden=True, fmt=INT),
            Col("days_to_goal", "Days to Goal", "int", hidden=True, fmt="0"),
        ],
    ),
    Table(
        "Launch Cohort", "launch_cohort_funding",
        "Share of final pledges raised by week since launch, per launch quarter.",
        [
            Col("launch_quarter", "Launch Quarter", "text", description="For example 2018 Q1"),
            Col("campaigns", "Cohort Campaigns", "int", fmt=INT),
            Col("week_since_launch", "Week", "int", fmt="0", description="0 is the first seven days"),
            Col("cumulative_pledged", "Cumulative Pledged", "money", hidden=True, fmt=EUR),
            Col("cumulative_share", "Cumulative Share", "number", hidden=True, fmt=PCT),
        ],
    ),
    Table(
        "Quality Issues", "data_quality_issues", "Findings of the latest ETL load, one row per rule.",
        [
            Col("rule_code", "Rule", "text"),
            Col("severity", "Severity", "text"),
            Col("entity", "Entity", "text"),
            Col("description", "Finding", "text"),
            Col("action", "Action", "text"),
            Col("record_count", "Records", "int", fmt=INT),
            Col("amount_eur", "Amount Affected", "money", fmt=EUR),
        ],
    ),
    Table(
        "Reconciliation", "reconciliation", "Control totals checked before each load.",
        [
            Col("check_name", "Check", "text"),
            Col("expected", "Expected", "money", fmt=INT),
            Col("actual", "Actual", "money", fmt=INT),
            Col("difference", "Difference", "money", fmt=INT),
            Col("passed", "Passed", "bool"),
            Col("note", "Note", "text"),
        ],
    ),
    Table(
        "Column Profile", "column_profile", "Completeness of every source column.",
        [
            Col("source_table", "Source Table", "text"),
            Col("column_name", "Column", "text"),
            Col("row_count", "Rows", "int", fmt=INT),
            Col("missing_count", "Missing", "int", fmt=INT),
            Col("distinct_count", "Distinct", "int", fmt=INT),
            Col("completeness", "Completeness", "number", fmt=PCT),
        ],
    ),
    Table(
        "ETL Runs", "etl_runs", "Pipeline history.",
        [
            Col("run_id", "Run", "int", fmt="0"),
            Col("started_at", "Started", "datetime", fmt="yyyy-mm-dd hh:nn"),
            Col("finished_at", "Finished", "datetime", hidden=True, fmt="yyyy-mm-dd hh:nn"),
            Col("status", "Run Status", "text"),
            Col("rows_extracted", "Rows Extracted", "int", fmt=INT),
            Col("rows_loaded", "Rows Loaded", "int", fmt=INT),
            Col("rows_quarantined", "Rows Quarantined", "int", fmt=INT),
            Col("duration_seconds", "Seconds", "number", fmt="0.0"),
        ],
    ),
    Table(
        "Metric Catalog", "metric_catalog", "Definitions from semantic/metrics/metrics.yaml.",
        [
            Col("metric_id", "Metric ID", "text", hidden=True),
            Col("name", "Metric", "text"),
            Col("status", "Availability", "text"),
            Col("definition", "Definition", "text"),
            Col("limitations", "Limitations", "text"),
        ],
    ),
]  # fmt: skip

# (from many, to one). All active, single direction: filters flow from dimensions to facts.
RELATIONSHIPS = [
    ("Donations", "Date Key", "Date", "Date Key"),
    ("Donations", "Campaign Key", "Campaign", "Campaign Key"),
    ("Donations", "Status Key", "Donation Status", "Status Key"),
    ("Donations", "Gift Band Key", "Gift Band", "Gift Band Key"),
    ("Campaign Results", "Campaign Key", "Campaign", "Campaign Key"),
    ("Campaign Results", "Launch Date Key", "Date", "Date Key"),
    ("Campaign SDG", "Campaign Key", "Campaign", "Campaign Key"),
    ("Campaign SDG", "SDG Number", "SDG", "SDG Number"),
]


@dataclass
class Measure:
    name: str
    dax: str
    fmt: str | None
    folder: str
    description: str
    hidden: bool = False


def _date(iso: str) -> str:
    year, month, day = (int(p) for p in iso.split("-"))
    return f"DATE ( {year}, {month}, {day} )"


def extra_measures() -> list[Measure]:
    """Report helpers that are not business metrics of their own."""
    w = {k: _date(v) for k, v in comparison_windows().items()}

    def window(start: str, end: str) -> str:
        return (
            "CALCULATE (\n    [Total Collected Funding],\n"
            f"    REMOVEFILTERS ( 'Date' ),\n    'Date'[Date] >= {w[start]},\n"
            f"    'Date'[Date] <= {w[end]}\n)"
        )

    sdg = "CROSSFILTER ( 'Campaign SDG'[Campaign Key], 'Campaign'[Campaign Key], BOTH )"
    return [
        Measure("Collected Current Window", window("current_start", "current_end"), EUR,
                "Time comparison", "Collected funding, May 2018 to February 2019"),
        Measure("Collected Prior Window", window("prior_start", "prior_end"), EUR,
                "Time comparison", "Collected funding, May 2017 to February 2018"),
        Measure("Collected Same Period Last Year",
                "CALCULATE ( [Total Collected Funding], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )",
                EUR, "Time comparison", "Same months one year earlier"),
        Measure("Monthly Growth vs Last Year",
                "VAR Stable = CALCULATE ( COUNTROWS ( 'Date' ), 'Date'[Is Stable Window] = TRUE () )\n"
                "VAR StableBefore = CALCULATE ( COUNTROWS ( 'Date' ), SAMEPERIODLASTYEAR ( 'Date'[Date] ), "
                "'Date'[Is Stable Window] = TRUE () )\n"
                "RETURN IF ( Stable > 0 && StableBefore > 0, "
                "DIVIDE ( [Total Collected Funding], [Collected Same Period Last Year] ) - 1 )",
                PCT, "Time comparison",
                "Blank unless both months have complete campaign coverage"),
        Measure("Gross Pledged by Launch", "SUM ( 'Campaign Results'[Pledged Amount] ) + 0", EUR,
                "Campaigns", "Everything pledged to campaigns launched in the period"),
        Measure("Minimum Goals", "SUM ( 'Campaign Results'[Minimum Goal] ) + 0", EUR,
                "Campaigns", "Sum of minimum goals of campaigns launched in the period"),
        Measure("Collected per Campaign", "DIVIDE ( [Total Collected Funding], "
                "CALCULATE ( DISTINCTCOUNT ( 'Donations'[Campaign Key] ) ) )", EUR,
                "Campaigns", "Average collected funding per campaign with donations"),
        Measure("Campaign Funding Rank",
                "IF ( HASONEVALUE ( 'Campaign'[Campaign Key] ), RANKX ( "
                "ALLSELECTED ( 'Campaign' ), [Total Collected Funding],, DESC, SKIP ) )",
                "0", "Campaigns", "Position by collected funding within the current filters"),
        Measure("Top 10 Campaign Share",
                "DIVIDE ( SUMX ( TOPN ( 10, ALLSELECTED ( 'Campaign'[Campaign Key] ), "
                "[Total Collected Funding], DESC ), [Total Collected Funding] ), "
                "CALCULATE ( [Total Collected Funding], ALLSELECTED ( 'Campaign' ) ) )",
                PCT, "Campaigns", "Share of collected funding raised by the ten largest campaigns"),
        Measure("SDG Campaigns", f"CALCULATE ( [Campaigns Launched], {sdg} )", INT, "SDG",
                "Campaigns linked to the goal. One campaign can count under several goals."),
        Measure("SDG Success Rate", f"CALCULATE ( [Campaign Success Rate], {sdg} )", PCT, "SDG",
                "Success rate of campaigns linked to the goal"),
        Measure("SDG Allocated Funding",
                "SUMX (\n    SUMMARIZE ( 'Campaign SDG', 'Campaign'[Campaign Key], "
                "'Campaign SDG'[SDG Number], 'Campaign SDG'[Allocation Weight] ),\n"
                "    'Campaign SDG'[Allocation Weight] * [Total Collected Funding]\n)",
                EUR, "SDG", "Collected funding split evenly over a campaign's goals, so goals add up"),
        Measure("Cohort Cumulative Share", "AVERAGE ( 'Launch Cohort'[Cumulative Share] )", "0%",
                "Cohorts", "Share of the cohort's final pledges raised by the end of the week"),
        Measure("Share of Gifts",
                "DIVIDE ( [Total Donations], CALCULATE ( [Total Donations], ALLSELECTED ( 'Gift Band' ) ) )",
                PCT, "Gifts", "Share of collected individual gifts within the current filters"),
        Measure("Share of Money",
                "DIVIDE ( [Individual Contributions], "
                "CALCULATE ( [Individual Contributions], ALLSELECTED ( 'Gift Band' ) ) )",
                PCT, "Gifts", "Share of individual contributions within the current filters"),
        Measure("Donor Retention", '"N/A"', None, "Not available",
                "The published donor code does not identify people. See Returning Backer Share."),
        Measure("Source Rows", "CALCULATE ( MAX ( 'ETL Runs'[Rows Extracted] ), "
                "'ETL Runs'[Run Status] = \"success\" )", INT, "Data quality", "Donation rows read"),
        Measure("Loaded Rows", "CALCULATE ( MAX ( 'ETL Runs'[Rows Loaded] ), "
                "'ETL Runs'[Run Status] = \"success\" )", INT, "Data quality", "Donation rows loaded"),
        Measure("Quarantined Rows", "CALCULATE ( MAX ( 'ETL Runs'[Rows Quarantined] ), "
                "'ETL Runs'[Run Status] = \"success\" )", INT, "Data quality", "Donation rows held back"),
        Measure("Checks Passed",
                "VAR Passed = CALCULATE ( COUNTROWS ( 'Reconciliation' ), 'Reconciliation'[Passed] = TRUE () ) + 0\n"
                "RETURN Passed & \" of \" & COUNTROWS ( 'Reconciliation' )",
                None, "Data quality", "Reconciliation checks that passed"),
        Measure("Average Completeness", "AVERAGE ( 'Column Profile'[Completeness] )", PCT,
                "Data quality", "Mean completeness over source columns"),
        Measure("Last Load", "FORMAT ( CALCULATE ( MAX ( 'ETL Runs'[Finished] ), "
                "'ETL Runs'[Run Status] = \"success\" ), \"d mmm yyyy\", \"en-US\" )", None, "Data quality",
                "Date of the latest successful load"),
        Measure("Title Funding Trend",
                "\"Collected funding by month\" & IF ( ISFILTERED ( 'Campaign'[Category] ), "
                "\": \" & CONCATENATEX ( VALUES ( 'Campaign'[Category] ), 'Campaign'[Category], \", \" ) )",
                None, "Titles", "Dynamic chart title", hidden=True),
        Measure("Title Campaign", "SELECTEDVALUE ( 'Campaign'[Campaign Name], \"All campaigns\" )",
                None, "Titles", "Dynamic page title", hidden=True),
        Measure("Executive Summary",
                "\"Donors and institutions funded campaigns with \" & FORMAT ( [Total Collected Funding], \"€#,0\" )\n"
                "    & \" from \" & FORMAT ( [Total Donations], \"#,0\" ) & \" gifts. \"\n"
                "    & FORMAT ( [Campaign Success Rate], \"0.0%\" ) & \" of campaigns were funded. The largest 10% of gifts brought \"\n"
                "    & FORMAT ( [Top 10% Gift Concentration], \"0.0%\" ) & \" of individual money, and \"\n"
                "    & FORMAT ( [Returning Backer Share], \"0.0%\" ) & \" of backers had been on Goteo before.\"",
                None, "Titles", "Summary sentence that follows the filters"),
    ]  # fmt: skip
