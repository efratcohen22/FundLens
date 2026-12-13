---
name: fundraising-analytics
description: Fundraising meaning and limits in FundLens. Use when defining a fundraising metric, interpreting donors, backers, retention, campaigns or matching, writing findings or recommendations, or working on the UJA case study.
---

# Fundraising analytics in FundLens

## Guidelines
- The Goteo donor code numbers runs of rows, not people. Retention, donor cohorts, reactivation, RFM, lifetime value and distinct donors are not available. Say so, and offer a proxy under its own name.
- Goteo is all-or-nothing: a campaign that misses its minimum goal returns the money. Pledged is not revenue.
- Campaign duration follows from Goteo's 40-day round, so it is an outcome. Do not recommend changing it.
- Match-funded campaigns differ from others in goals, selection and timing. Write "associated with", not "caused by".
- UJA figures use the UJA-Federation column, never the consolidated total, which includes donor-advised funds.

## Validation rules
- Every recommendation names its evidence, its sample size and what would change it.
- Every claim about people uses `backers`, which are unique inside one campaign only.
- No figure appears without a query, a script or a page reference behind it.
- Nothing suggests that UJA commissioned or endorsed this work, or that Goteo donors are UJA donors.

## Conventions
- Status words: supported, proxy, unsupported. They match the marks in the web app.
- `semantic/donor_engine.py` holds real donor metrics for data with persistent IDs. It is tested on synthetic data and refuses the Goteo file.
