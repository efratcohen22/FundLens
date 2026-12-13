# FundLens

[![CI](https://github.com/efratcohen22/FundLens/actions/workflows/ci.yml/badge.svg)](https://github.com/efratcohen22/FundLens/actions/workflows/ci.yml)

**Fundraising Intelligence Platform.** AI-powered business intelligence for fundraising and social impact.

FundLens takes a public crowdfunding dataset from raw files to decisions: a tested data pipeline, a PostgreSQL
warehouse, one governed definition for every metric, a Power BI report, a web application, and an assistant that
answers questions without being able to invent a number.

![Executive dashboard](screenshots/web/01_executive_dashboard.png)

## What it found

Data: 487 campaigns and 65,551 transactions on Goteo, a Spanish crowdfunding platform, February 2017 to June 2019.

- **€3,395,628 was collected**, 97.1% of what was pledged. In ten comparable months, funding grew 22.6%.
- **The first week is the best early signal.** Campaigns under 10% of their goal after seven days succeeded
  53.8% of the time (104 campaigns). Those above 30% almost always did (201 of 202).
- **A few large gifts carry the money.** Gifts of €100 and more are 13.9% of gifts and 56.2% of the value.
- **Live match-funding is associated with higher success**: 91.9% against 82.6% for standard campaigns.
  The groups differ in other ways too, so this is not proof of cause.

Evidence, sample sizes and limits: [ANALYSIS_FINDINGS.md](docs/ANALYSIS_FINDINGS.md).

## The finding that shaped the project

The dataset has a donor code, so retention and donor lifetime value look easy. They are not possible. The code goes
up by one whenever the donor changes between neighboring rows, and it never returns to an earlier value. It numbers
runs of rows, not people.

FundLens tests this on every load. Person-level metrics are shown as "Not in the data", with the reason and the
closest honest substitute, in the web app, in Power BI and in the assistant. The code for real donor retention,
cohorts and RFM exists and is tested on a small synthetic ledger, and it refuses to run on this dataset.

## What is in it

| Part | What it does |
|---|---|
| [`etl/`](etl) | Extracts, checks, cleans and loads the data. Rejected rows are quarantined with a reason. Ten reconciliation checks must pass |
| [`database/`](database) | Star schema, migrations, views, twenty business questions in SQL ([results](docs/SQL_ANALYSIS.md)) |
| [`semantic/`](semantic) | One YAML file defines 21 metrics and explains 10 that are not possible. SQL and DAX come from it |
| [`powerbi/`](powerbi) | Editable Power BI project: four report pages, a drill-through page and a tooltip page |
| [`backend/`](backend) | FastAPI service with read-only database access |
| [`frontend/`](frontend) | React application with eight pages, keyboard and screen-reader support |
| [`ai/`](ai) | FundLens Assistant, its guardrails and a benchmark of 48 questions |
| [`case-studies/uja/`](case-studies/uja) | Separate study of UJA-Federation of New York's public filings, in US dollars |

```mermaid
flowchart LR
    A[Harvard Dataverse<br/>CSV and ODS] --> B[ETL<br/>Python, pandas]
    B --> C[(PostgreSQL 17<br/>star schema)]
    B --> Q[Quarantine and<br/>quality report]
    C --> D[Read-only views]
    S[Metric catalog<br/>YAML] --> E[Semantic engine]
    D --> E
    E --> F[FastAPI]
    F --> G[React app]
    F --> H[Assistant]
    H <-.plan and wording only.-> I[Claude API]
    D --> P[Power BI]
    S -->|DAX| P
```

## Run it

You need Python 3.13, Node 22 and PostgreSQL 17.

```bash
cp .env.example .env                               # then set three passwords
python -m venv .venv && . .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.lock.txt
python scripts/download_data.py                    # 10 MB from Harvard Dataverse, checksums verified
python -m etl.pipeline                             # migrate, load, reconcile
uvicorn backend.app.main:app                       # http://localhost:8000/docs
npm ci --prefix frontend && npm run dev --prefix frontend   # http://localhost:5173
```

With Docker, after creating `.env`: `docker compose up --build`, then open http://localhost:8080.
CI builds this stack from scratch, loads the real data and runs the browser tests against it.

Windows without Docker or administrator rights: [ENVIRONMENT_SETUP.md](ENVIRONMENT_SETUP.md).

The assistant works without an API key in a labelled, rule-based **demo mode**. With `ANTHROPIC_API_KEY` set it uses Claude.

## Power BI

![Power BI executive overview](screenshots/powerbi/01_executive_overview.png)

Open `powerbi/FundLens.pbip` in Power BI Desktop and follow [POWER_BI_SETUP.md](docs/POWER_BI_SETUP.md).

## How it was checked

| Check | Result on December 13, 2026, on the development machine |
|---|---|
| Python tests on real PostgreSQL | 194 passed. The paid live test and the separately run browser tests were skipped. Coverage 94% |
| Browser tests in Microsoft Edge | 25 passed, including WCAG 2 A and AA checks on eight pages |
| Frontend component tests | 11 passed |
| DAX against SQL, in Power BI Desktop | 63 metric values and 29 months, no difference |
| Assistant benchmark, demo mode | 44 of 48 on the first run, 48 of 48 after fixes |
| Assistant with the live Claude API | **Not measured.** No key was available |

Details: [TESTING.md](docs/TESTING.md) and [AI_EVALUATION.md](docs/AI_EVALUATION.md).

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [Data dictionary and ERD](docs/DATA_DICTIONARY.md) ·
[Data lineage](docs/DATA_LINEAGE.md) · [Data quality](docs/DATA_QUALITY_REPORT.md) ·
[Metrics glossary](docs/METRICS_GLOSSARY.md) · [SQL analysis](docs/SQL_ANALYSIS.md) ·
[Findings](docs/ANALYSIS_FINDINGS.md) · [Security](docs/SECURITY.md) · [Limitations](docs/LIMITATIONS.md) ·
[Portfolio case study](docs/PORTFOLIO_CASE_STUDY.md)

## Data and credits

- Goteo dataset: [doi.org/10.7910/DVN/KTIX3D](https://doi.org/10.7910/DVN/KTIX3D), Harvard Dataverse, version 3.0,
  CC0 1.0. The raw files are downloaded, not stored here.
- UJA case study: public Form 990 data and audited statements. FundLens is independent and is not affiliated with or
  endorsed by Goteo or UJA-Federation of New York.
- Built with AI assistance (Claude Code). The specification, review and responsibility are the author's.
