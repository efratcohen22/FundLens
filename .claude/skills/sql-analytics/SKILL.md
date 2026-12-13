---
name: sql-analytics
description: SQL analysis on the FundLens warehouse. Use when writing or reviewing queries in database/queries, answering a business question with SQL, or checking a number shown in the app or in Power BI.
---

# SQL analytics in FundLens

## Guidelines
- Read from `analytics.*`, using the `fundlens_reader` role. Never query `warehouse` for analysis.
- If the metric is in `semantic/metrics/metrics.yaml`, use its expression. Do not write a second version.
- Compare calendar periods only inside May 2017 to February 2019 (`is_stable_window`). Coverage outside it is partial.
- Filter by `is_collected` for money received. Without it the figure is pledges, so call it pledged.
- Separate `individual` from `institutional_match` before talking about donors.
- Multiply by `allocation_weight` when summing amounts by SDG.
- Show the group size next to a rate. Fewer than 30 campaigns is an indication, not a finding.

## Validation rules
- Totals tie to the headline metrics: EUR 3,395,628 collected, 487 campaigns.
- Joins do not change row counts. Check with a count before and after.
- Every query file starts with four comments: `question`, `logic`, `finding`, `limits`.
- After a change run `python scripts/run_sql_analysis.py` and read the new results. Update `finding` if a number moved.

## Conventions
- One file per question, numbered, in `database/queries/`. CTE names are nouns.
- The word "donor" needs a person identifier, which this data does not have. Write "backer" or "gift".
