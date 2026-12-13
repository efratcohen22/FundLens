"""Run analysis.sql on the case study data, check it, and write ANALYSIS.md and the charts.

python case-studies/uja/analyze.py
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
INK, MUTED, GRID = "#14233B", "#5B6B82", "#E3E8ED"
TEAL, OCHRE, GREY = "#008E7F", "#C77F12", "#A9B4C0"


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    for name in ("form_990", "audited_lines", "documents"):
        pd.read_csv(HERE / "data" / f"{name}.csv").to_sql(name, connection, index=False)
    connection.executescript(queries()["setup"][1])
    return connection


def queries() -> dict[str, tuple[dict[str, str], str]]:
    """Split analysis.sql into named blocks with their comment headers."""
    blocks = re.split(r"^-- name: (\w+)\n", (HERE / "analysis.sql").read_text("utf-8"), flags=re.M)[1:]
    return {
        name: (dict(re.findall(r"^-- (title|note): (.+)$", body, flags=re.M)), body)
        for name, body in zip(blocks[::2], blocks[1::2], strict=True)
    }


def run(connection: sqlite3.Connection, name: str) -> pd.DataFrame:
    return pd.read_sql(queries()[name][1], connection)


def check(connection: sqlite3.Connection) -> list[str]:
    """Accounting identities the extraction must satisfy. Raises on the first failure."""
    lines = pd.read_sql("SELECT * FROM audited_lines", connection)
    wide = lines.pivot_table(index=["fiscal_year", "scope"], columns="line_key", values="amount_usd")
    uja = wide.xs("UJA-Federation", level="scope")
    tied = run(connection, "reconciliation").set_index("fiscal_year")
    checks = {
        "Grants and other programs add up to total program services":
            (wide.grants + wide.other_program - wide.program_total).abs().max() == 0,
        "Program, fundraising and management add up to total expenses":
            (wide.program_total + wide.fundraising + wide.management_general - wide.total_expenses)
            .abs().max() == 0,
        "Each year opens with the net assets the previous year closed with":
            (uja.net_assets_end.shift() - uja.net_assets_begin).dropna().abs().max() == 0,
        # FY2025 comes in whole dollars and the statements in thousands, so allow the rounding.
        "Net assets match Form 990 in every year, within $1 thousand":
            tied.net_assets_gap.abs().max() <= 1,
        "Contributions match Form 990 after the five known differences, within $1 thousand":
            tied.contributions_gap.abs().max() <= 1,
    }  # fmt: skip
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise AssertionError(failed)
    return list(checks)


def axes(title: str, subtitle: str) -> tuple[plt.Figure, plt.Axes]:
    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "text.color": INK,
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})  # fmt: skip
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=150)
    fig.subplots_adjust(top=0.80, left=0.07, right=0.97, bottom=0.12)
    fig.text(0.07, 0.94, title, fontsize=13, fontweight="bold")
    fig.text(0.07, 0.88, subtitle, fontsize=9.5, color=MUTED)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    return fig, ax


def charts(connection: sqlite3.Connection) -> None:
    out = HERE / "charts"
    out.mkdir(exist_ok=True)

    data = run(connection, "long_run")
    fig, ax = axes("Contributions doubled in fiscal 2024, then stayed above every earlier year",
                   "Form 990 contributions, USD millions, fiscal years ending June 30")  # fmt: skip
    bars = ax.bar(data.fiscal_year, data.contributions_m, width=0.68,
                  color=[OCHRE if y == 2024 else TEAL for y in data.fiscal_year])  # fmt: skip
    for bar, year in zip(bars, data.fiscal_year, strict=True):
        if year in (2011, 2023, 2024, 2025):
            ax.annotate(f"{bar.get_height():.0f}", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                        xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9)  # fmt: skip
    ax.set_xticks(data.fiscal_year)
    fig.savefig(out / "contributions.png")

    data = run(connection, "underlying_giving")
    fig, ax = axes("Without the emergency campaign, growth arrived a year later",
                   "Outside contributions, USD millions, audited statements, UJA-Federation column")  # fmt: skip
    years = data.fiscal_year.astype(str)
    ax.bar(years, data.underlying_m, width=0.5, color=TEAL, label="All other giving")
    ax.bar(years, data.israel_emergency_m, width=0.5, bottom=data.underlying_m, color=OCHRE,
           edgecolor="white", linewidth=1.5, label="Israel Emergency campaign")  # fmt: skip
    for i, row in enumerate(data.itertuples()):
        ax.text(i, row.underlying_m / 2, f"{row.underlying_m:.0f}", ha="center", va="center", color="white")
        ax.text(
            i,
            row.outside_contributions_m + 6,
            f"{row.outside_contributions_m:.0f} total",
            ha="center",
            fontsize=9,
        )
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.savefig(out / "underlying_giving.png")

    data = run(connection, "cost_to_raise")
    fig, ax = axes("The fiscal 2024 drop in fundraising cost came from the emergency campaign",
                   "Fundraising expense, US cents per dollar of outside contributions")  # fmt: skip
    ax.plot(years, data.cents_without_emergency, color=GREY, linewidth=2, marker="o", markersize=7)
    ax.plot(years, data.cents_per_dollar, color=TEAL, linewidth=2, marker="o", markersize=7)
    for i, row in enumerate(data.itertuples()):
        ax.text(i, row.cents_per_dollar - 1.7, f"{row.cents_per_dollar:.1f}", ha="center", fontsize=9)
        if row.cents_without_emergency != row.cents_per_dollar:
            ax.text(
                i,
                row.cents_without_emergency + 0.9,
                f"{row.cents_without_emergency:.1f}",
                ha="center",
                fontsize=9,
            )
    ax.text(2.1, 22.3, "Without the emergency campaign", fontsize=9, color=MUTED, ha="left", va="center")
    ax.text(2.12, 9.9, "As reported", fontsize=9, color=TEAL, ha="left", va="center")
    ax.set_ylim(0, 26)
    fig.savefig(out / "cost_to_raise.png")


def cell(column: str, value: float) -> str:
    if pd.isna(value):
        return ""
    return f"{value:,.1f}" if column.endswith(("_m", "_pct", "_times")) or "cents" in column else (
        f"{value:.0f}" if column == "fiscal_year" else f"{value:,.0f}"
    )  # fmt: skip


def main() -> None:
    connection = connect()
    checks = check(connection)
    out = [
        "# UJA case study: query results", "",
        "Generated by `python case-studies/uja/analyze.py` from [analysis.sql](analysis.sql). "
        "Independent work on public filings, not affiliated with or endorsed by UJA-Federation of New York.", "",
        "## Checks that passed on this data", "", *[f"- {name}" for name in checks], "",
    ]  # fmt: skip
    for name, (header, _) in queries().items():
        if name == "setup":
            continue
        frame = run(connection, name)
        out += [f"## {header['title']}", "", header["note"], "",
                "| " + " | ".join(frame.columns) + " |", "|" + "---|" * len(frame.columns),
                *["| " + " | ".join(cell(c, v) for c, v in zip(frame.columns, row, strict=True)) + " |"
                  for row in frame.to_numpy()], ""]  # fmt: skip
    (HERE / "ANALYSIS.md").write_text("\n".join(out), "utf-8", newline="\n")
    charts(connection)
    print(f"{len(checks)} checks passed, ANALYSIS.md and 3 charts written")


if __name__ == "__main__":
    main()
