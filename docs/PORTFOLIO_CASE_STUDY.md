# Portfolio Case Study: FundLens

## Problem

Fundraising teams ask simple questions: how much did we raise, what works, who comes back? The numbers often differ
between a dashboard, a spreadsheet and a colleague, and nobody can say which one is right. FundLens answers such
questions from public data, with one definition per metric and a visible reason whenever an answer is not possible.

## Approach

1. **Question the data first.** I profiled 75,840 transactions on 487 campaigns. Testing the donor code showed that it
   counts runs of rows, not people. That ruled out retention and RFM, which most analyses would have reported.
2. **Make loading strict.** Every row is loaded or quarantined with a reason, and ten control totals must match,
   including the totals in the published paper.
3. **Define each metric once.** One YAML catalog produces the SQL for the app and the DAX for Power BI.
4. **Limit what the AI can do.** The model chooses a metric and writes a sentence. Code writes the SQL, the database
   allows only reading, and a sentence with a number that is not in the result is thrown away.
5. **Check with something independent.** SQL against pandas, DAX against SQL, the assistant against an answer key built
   from the raw files.

## Results

- €3.40 million in collected funding, reconciled to the published total.
- A usable early signal: campaigns under 10% of their goal after a week succeeded 53.8% of the time, against 99.5% above 30%.
- 21 governed metrics with the same value in SQL and Power BI, and 10 metrics documented as not possible.
- An assistant that answered 44 of 48 benchmark questions on its first run in rule-based mode. The Claude mode is built
  and tested with a stand-in, and has not been measured.

## A second study, with public filings

The UJA-Federation of New York case study reads audited statements and Form 990 data. It shows that contributions
doubled in fiscal 2024, that the base grew a year later, and that quoting the consolidated total would overstate UJA's
own grants 4.6 times. Contributions in the two sources match to the nearest thousand dollars. It is independent work and
is not affiliated with UJA.

## What I would do differently

- Test the meaning of identifiers on the first day, before planning any metric.
- Write the benchmark questions before the rules, with someone else writing the holdout set.
- Run the stack in CI from the start.

## Tools

Python, pandas, PostgreSQL, SQLAlchemy, Alembic, Power BI (DAX, Power Query, PBIP), FastAPI, React, TypeScript, Claude
API, pytest, Playwright, Docker, GitHub Actions. Built with AI assistance (Claude Code).
