"""Build and execute notebooks/01_exploratory_analysis.ipynb from the cells below.

    python scripts/build_eda_notebook.py

The notebook reads the raw files, not the warehouse: it documents what was
learned about the source before the ETL rules were written.
"""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "notebooks" / "01_exploratory_analysis.ipynb"

CELLS = [
    ("md", """# Exploratory analysis of the Goteo dataset

Source: Harvard Dataverse, doi:10.7910/DVN/KTIX3D v3.0 (CC0). Amounts in EUR.

The goal is not a set of charts. It is to find out **what this data can and cannot support** before any dashboard is built."""),
    ("code", """from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RAW = Path("../data/raw") if Path("../data/raw").exists() else Path("data/raw")
plt.rcParams.update({"figure.figsize": (9, 3.4), "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#EBEFF3", "axes.axisbelow": True,
                     "font.size": 10, "axes.titleweight": "bold", "axes.titlelocation": "left"})
TEAL, BLUE, OCHRE, SLATE = "#008E7F", "#3F63B5", "#C77F12", "#5B6B82"

gifts = pd.read_csv(RAW / "Goteo_donations_detail_v3.csv", dtype=str, keep_default_na=False).rename(columns=str.strip)
campaigns = pd.read_csv(RAW / "Goteo_dataset_coded_v2.csv", dtype=str, keep_default_na=False).rename(columns=str.strip)
gifts["amount"] = pd.to_numeric(gifts["D_AMOUNT"])
gifts["at"] = pd.to_datetime(gifts["D_DATETIME"])
gifts["user"] = pd.to_numeric(gifts["D_USER"])
print(f"{len(gifts):,} donation rows, {gifts['PROJECT ID'].nunique()} projects")
print(f"{len(campaigns):,} campaigns")"""),
    ("md", """## 1. Do the two files describe the same campaigns?

No. Some donations belong to projects that are missing from the campaign table. They have no goal, status or category."""),
    ("code", """orphan = ~gifts["PROJECT ID"].isin(campaigns["PROJECT ID"])
print(f"Orphan rows: {orphan.sum():,} in {gifts.loc[orphan, 'PROJECT ID'].nunique()} projects, EUR {gifts.loc[orphan, 'amount'].sum():,.0f}")
monthly = gifts.assign(month=gifts["at"].dt.to_period("M").dt.to_timestamp(), orphan=np.where(orphan, "missing campaign", "in scope"))
table = monthly.pivot_table(index="month", columns="orphan", values="amount", aggfunc="sum").fillna(0)
ax = table[["in scope", "missing campaign"]].div(1000).plot.bar(stacked=True, color=[TEAL, OCHRE], width=.85)
ax.set_xticks(range(len(table)), [d.strftime("%b %y") for d in table.index], rotation=60)
ax.set(title="Pledged money by month, EUR thousand", xlabel=""); ax.legend(frameon=False); plt.show()"""),
    ("md", """**Decision.** Orphans are quarantined and reported, never silently dropped. Missing projects cluster at the end of the period, so months after February 2019 are not comparable. The first campaign was published on 8 February 2017, so the first months under-count too. Comparisons use May 2017 to February 2019 only."""),
    ("md", """## 2. Is `D_USER` a donor?

Retention, cohorts and RFM all need an ID that stays the same when a person gives again. The column looks like one. The test: what happens to the code from one row to the next?"""),
    ("code", """known = gifts.loc[gifts["user"] != 0, ["user", "PROJECT ID"]]
steps = known["user"].diff().dropna()
runs = (known["user"] != known["user"].shift()).sum()
print("Step between neighbouring rows:", steps.value_counts().to_dict())
print(f"Distinct codes: {known['user'].nunique():,}   uninterrupted runs: {runs:,}")
print("Codes seen in more than one project:", (known.groupby('user')['PROJECT ID'].nunique() > 1).sum())"""),
    ("code", """sample = known.head(3000).reset_index(drop=True)
rng = np.random.default_rng(1)
real = pd.Series(rng.choice(2000, size=3000, p=(w := 1 / np.arange(1, 2001) ** .6) / w.sum()))
fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.2))
a.plot(sample["user"], ".", ms=2, color=TEAL); a.set(title="D_USER in the file", xlabel="row", ylabel="code")
b.plot(real, ".", ms=2, color=SLATE); b.set(title="Simulated: how a real donor ID looks", xlabel="row"); plt.tight_layout(); plt.show()"""),
    ("md", """The code only ever stays or rises by one. It counts **runs of consecutive rows by the same user**, so a person who gives again later gets a new number. Two gifts by one person cannot be linked.

**Decision.** Donor retention, donor cohorts, reactivation, RFM and donor value are reported as N/A. The campaign table has Goteo's own counts of new and returning backers, and those are used as clearly labelled proxies. The ETL repeats this test on every load, so a future extract with real IDs would be recognised."""),
    ("md", """## 3. What is one row?

The paper reports 55,419 donations. The file has more rows than that."""),
    ("code", """inside = gifts[~orphan]
match = ~inside["D_MATCHES"].str.upper().isin(["NO", ""])
print(f"Rows in scope: {len(inside):,} = {(~match).sum():,} individual gifts + {match.sum():,} institutional matches")
print(f"Sum of BACKERS in the campaign table: {pd.to_numeric(campaigns['BACKERS']).sum():,}")
print(inside["D_STATUS"].value_counts().to_string())"""),
    ("md", """55,419 is the number of *backers per campaign*, not donations. Every match is its own row, so it must be excluded from gift counts and averages. Returned money is also in the file, so "pledged" and "collected" are different metrics."""),
    ("md", "## 4. How are gift amounts distributed?"),
    ("code", """paid = inside[(inside["D_STATUS"] == "Collected") & ~match]["amount"]
print(paid.describe(percentiles=[.5, .9, .99]).round(1).to_string())
ordered = paid.sort_values(ascending=False); lorenz = ordered.cumsum() / ordered.sum()
fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.2))
a.hist(paid[paid > 0], bins=np.logspace(0, 4.5, 40), color=TEAL); a.set_xscale("log"); a.set(title="Gift size, log scale", xlabel="EUR", ylabel="gifts")
b.plot(np.arange(1, len(lorenz) + 1) / len(lorenz) * 100, lorenz * 100, color=TEAL, lw=2)
share = lorenz.iloc[int(np.ceil(len(lorenz) * .1)) - 1] * 100
b.plot([10], [share], "o", color=OCHRE); b.annotate(f"top 10% of gifts: {share:.1f}% of money", (10, share), (18, share - 12))
b.set(title="Concentration", xlabel="% of gifts, largest first", ylabel="% of money"); plt.tight_layout(); plt.show()"""),
    ("md", """The mean is about twice the median, so both are shown. Outliers are detected on log amounts and flagged, not removed: a EUR 5,000 gift is real money."""),
    ("md", "## 5. Goals, duration and momentum"),
    ("code", """c = pd.DataFrame({"project": campaigns["PROJECT ID"], "won": campaigns["STATUS"].eq("funded"),
                  "start": pd.to_datetime(campaigns["PUBLISHED"]), "end": pd.to_datetime(campaigns["FINISHED"]),
                  "goal": pd.to_numeric(campaigns["MINCOST"]), "amount": pd.to_numeric(campaigns["AMOUNT"])})
c["days"] = (c["end"] - c["start"]).dt.days
print(c.groupby("won")["days"].describe()[["count", "min", "50%", "max"]].to_string())"""),
    ("md", """Unfunded campaigns all end after about 40 days, because Goteo opens a second round only for campaigns that reached their minimum. **Duration is a result of success, not a cause**, so it must not be used as a success factor."""),
    ("code", """early = inside.merge(c, left_on="PROJECT ID", right_on="project")
early = early[(early["at"] - early["start"]).dt.days < 7].groupby("project")["amount_x"].sum()
c["week1"] = c["project"].map(early).fillna(0) / c["goal"]
bands = pd.cut(c["week1"], [-1, .1, .2, .3, 99], labels=["under 10%", "10-20%", "20-30%", "30% or more"], right=False)
out = c.groupby(bands, observed=True)["won"].agg(["size", "mean"])
ax = (out["mean"] * 100).plot.bar(color=TEAL, width=.6, rot=0)
for i, (n, m) in enumerate(out.itertuples(index=False)): ax.annotate(f"{m:.1%} (n={n})", (i, m * 100), ha="center", va="bottom")
ax.set(title="Success rate by share of the goal raised in the first week", xlabel="", ylabel="%", ylim=(0, 112)); plt.show()"""),
    ("md", """First-week progress separates campaigns strongly. This is an early signal, not proof that pushing the first week would change the outcome: popular campaigns start fast *and* succeed.

## What the ETL has to do

| Finding | Rule |
|---|---|
| 56 projects missing from the campaign table | quarantine, report the amount |
| `D_USER` is a run counter | block donor-level metrics, test on every load |
| Match rows mixed with gifts | separate `donation_type` |
| Returned money in the same column | pledged and collected are two metrics |
| Incomplete first and last months | stable window for every comparison |
| Right-skewed amounts | flag outliers on the log scale, show median with mean |"""),
]  # fmt: skip


def main() -> None:
    notebook = nbformat.v4.new_notebook(
        metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}
    )
    make = {"md": nbformat.v4.new_markdown_cell, "code": nbformat.v4.new_code_cell}
    notebook.cells = [make[kind](source) for kind, source in CELLS]
    for number, cell in enumerate(notebook.cells):
        cell["id"] = f"cell-{number:02}"  # stable ids keep diffs small
    NotebookClient(notebook, timeout=180, resources={"metadata": {"path": str(TARGET.parent)}}).execute()
    for cell in notebook.cells:
        cell.metadata.pop("execution", None)
    nbformat.write(notebook, TARGET)
    print(f"written {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
