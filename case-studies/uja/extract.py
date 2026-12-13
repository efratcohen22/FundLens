"""Turn UJA-Federation of New York's public filings into two small CSV files.

    python case-studies/uja/extract.py

Every figure is read from its source by this script; none is typed by hand,
except the FY2025 Form 990 row (see FORM_990_FY2025). The PDFs stay in
sources/, which Git ignores. Nothing here touches the Goteo warehouse.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

import pypdfium2
import requests

HERE = Path(__file__).parent
SOURCES, DATA = HERE / "sources", HERE / "data"
EIN = "510172429"
LEGAL_NAME = "United Jewish Appeal Federation Of Jewish Philanthropies Of Ny Inc"
API = f"https://projects.propublica.org/nonprofits/api/v2/organizations/{EIN}.json"
PROFILE = f"https://projects.propublica.org/nonprofits/organizations/{EIN}"
ASSETS = "https://www.ujafedny.org/api/v2/assets"

# Fiscal year -> file and the columns of its consolidating statement, left to right.
# The last column of FY2022, FY2024 and FY2025 repeats the prior year's total.
UJA, JCF, TOTAL = "UJA-Federation", "Jewish Communal Fund", "Consolidated total"
STATEMENTS = {
    2022: ("Audited-Financial-Statements-FY2022.pdf",
           [UJA, JCF, "Gruss Funds", "Supporting", "Other", "Eliminations", TOTAL, "Prior year"]),
    2023: ("Audited-Financial-Statements-FY23-v2-min.pdf",
           [UJA, "JIIF", JCF, "Gruss Funds", "Supporting", "Other", "Eliminations", TOTAL]),
    2024: ("Audited-Financial-Statements-FYE-6-30.pdf",
           [UJA, "JIIF", JCF, "Gruss Funds", "Supporting", "Other", "Eliminations", TOTAL, "Prior year"]),
    2025: ("2025-Audited-Financial-Statements.pdf",
           [UJA, "JIIF", JCF, "Supporting", "Other", "Eliminations", TOTAL, "Prior year"]),
}  # fmt: skip
KEEP = (UJA, JCF, TOTAL)

# line key -> (PDF page, start of the printed label). Page 5: without donor restrictions. Page 6: with.
LINES = {
    "annual_giving_unrestricted": (5, "Annual giving contributions, including event"),
    "event_costs": (5, "Less event and mission costs"),
    "uncollectible_unrestricted": (5, "Less provision for uncollectible"),
    "legacies_unrestricted": (5, "Legacies and bequests"),
    "split_interest_unrestricted": (5, "Split-interest agreements"),
    "split_interest_change_unrestricted": (5, "Change in value of split-interest"),
    "donated_goods": (5, "Donated goods and services"),
    "related_unrestricted": (5, "Contributions from related organizations under common control"),
    "contributions_unrestricted": (5, "under common control and excluding amounts raised on behalf"),
    "grants": (5, "Grants (note 10)"),
    "other_program": (5, "Other program services"),
    "program_total": (5, "Total grants and other program services"),
    "fundraising": (5, "Fundraising"),
    "management_general": (5, "Management and general"),
    "total_expenses": (5, "Total expenses before grants"),
    "annual_giving_restricted": (6, "Annual giving contributions"),
    "special_giving_restricted": (6, "Special giving contributions"),
    "uncollectible_restricted": (6, "Less provision for uncollectible"),
    "endowment_contributions": (6, "Endowment contributions"),
    "legacies_restricted": (6, "Legacies and bequests"),
    "split_interest_restricted": (6, "Split-interest agreements"),
    "split_interest_change_restricted": (6, "Change in value of split-interest"),
    "related_restricted": (6, "Contributions from related organizations under common control"),
    "contributions_restricted": (6, "Net campaign revenue including contributions"),
    "donor_designation": (6, "Changes of donor"),
    "net_assets_begin": (6, "Net assets at beginning of year"),
    "net_assets_end": (6, "Net assets at end of year"),
}
AMOUNT = re.compile(r"\([\d,]+\)|[\d,]*\d|—")
# Figures printed inside a label, for the UJA-Federation column only.
IN_LABEL = {
    "event_revenue": (5, re.compile(r"event and mission revenue of \$([\d,]+)")),
    "israel_emergency": (6, re.compile(r"Israel Emergency of \$([\d,]+)")),
}
# Printed only in the year it happened: assets received when the Gruss Funds were dissolved.
DISSOLUTION = "Distribution from dissolution of consolidated entity"

FORM_990 = {  # API field -> our column
    "totrevenue": "total_revenue", "totcntrbgfts": "contributions", "totprgmrevnue": "program_revenue",
    "invstmntinc": "investment_income", "netgnls": "net_gain_on_sales", "netincfndrsng": "net_event_income",
    "totfuncexpns": "total_expenses", "totassetsend": "total_assets", "totliabend": "total_liabilities",
    "totnetassetend": "net_assets",
}  # fmt: skip
# The API has no line items for FY2025 yet. These are the figures on the profile page,
# read on 2026-12-13. Revenue and assets are checked against the API's summary below.
FORM_990_FY2025 = {
    "total_revenue": 350_493_949, "contributions": 280_005_322, "program_revenue": 997_504,
    "investment_income": 25_254_252, "net_gain_on_sales": None, "net_event_income": None,
    "total_expenses": 373_956_755, "total_assets": 1_879_881_738, "total_liabilities": 175_988_196,
    "net_assets": 1_703_893_542,
}  # fmt: skip


def download(url: str, target: Path) -> Path:
    if not target.exists():
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        target.write_bytes(response.content)
    return target


def amount(printed: str) -> int:
    if printed == "—":
        return 0
    value = int(printed.strip("()").replace(",", ""))
    return -value if printed.startswith("(") else value


def read_line(page_text: str, label: str, columns: list[str]) -> dict[str, int]:
    """The last len(columns) amounts on the line, so numbers inside a label do not count."""
    for line in page_text.splitlines():
        if line.startswith(label):
            tokens = AMOUNT.findall(line)
            if len(tokens) >= len(columns):
                return dict(zip(columns, map(amount, tokens[-len(columns) :]), strict=True))
    raise ValueError(f"line not found: {label}")


def audited_rows() -> list[dict]:
    rows = []
    for year, (file, columns) in STATEMENTS.items():
        pdf = pypdfium2.PdfDocument(download(f"{ASSETS}/{file}", SOURCES / file))
        pages = {n: pdf[n - 1].get_textpage().get_text_range().replace("\r", "") for n in (5, 6)}

        def put(key: str, page: int, scope: str, value: int, *, year: int = year, file: str = file) -> None:
            rows.append({"fiscal_year": year, "scope": scope, "line_key": key,
                         "amount_usd": value * 1000, "document": file, "pdf_page": page})  # fmt: skip

        for key, (page, label) in LINES.items():
            values = read_line(pages[page], label, columns)
            for scope in KEEP:
                put(key, page, scope, values[scope])
        for key, (page, pattern) in IN_LABEL.items():
            found = pattern.search(pages[page])
            if found:
                put(key, page, UJA, amount(found[1]))
        if DISSOLUTION in pages[6]:
            put("dissolution_distribution", 6, UJA, read_line(pages[6], DISSOLUTION, columns)[UJA])
    return rows


def form_990_rows() -> list[dict]:
    data = json.loads(download(API, SOURCES / "propublica_510172429.json").read_text("utf-8"))
    organization = data["organization"]
    if (str(organization["ein"]), organization["name"]) != (EIN, LEGAL_NAME):
        raise ValueError(f"EIN {EIN} belongs to {organization['name']!r}")
    rows = [
        {"fiscal_year": f["tax_prd_yr"], **{name: f[field] for field, name in FORM_990.items()},
         "source": "API"}
        for f in data["filings_with_data"]
    ]  # fmt: skip
    for field, name in (("revenue_amount", "total_revenue"), ("asset_amount", "total_assets")):
        if organization[field] != FORM_990_FY2025[name]:
            raise ValueError(f"FY2025 {name} differs from the API summary")
    rows.append({"fiscal_year": 2025, **FORM_990_FY2025, "source": "Profile page"})
    return sorted(rows, key=lambda r: r["fiscal_year"])


def save(name: str, rows: list[dict]) -> None:
    with open(DATA / name, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def main() -> None:
    SOURCES.mkdir(exist_ok=True)
    DATA.mkdir(exist_ok=True)
    save("form_990.csv", form_990_rows())
    save("audited_lines.csv", audited_rows())
    save("documents.csv", [
        {"document": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
         "url": API if f.suffix == ".json" else f"{ASSETS}/{f.name}"}
        for f in sorted(SOURCES.iterdir())
    ])  # fmt: skip


if __name__ == "__main__":
    main()
