# Progress

Last updated December 13, 2026. Status words: **done** means built and checked, **partly checked** means built with a named gap.

| Phase | Status | Gap |
|---|---|---|
| 0 Environment, skills, MCP | done | The owner still approves the MCP server in Claude Code |
| 1 Foundation and branding | done | |
| 2 Data acquisition | done | |
| 3 EDA, ETL, data quality | done | |
| 4 Warehouse and ERD | done | |
| 5 Twenty SQL questions | done | Person-level questions are answered with named substitutes |
| 6 Semantic layer | done | |
| 7 Power BI | partly checked | PostgreSQL mode not opened in Desktop |
| 8 Interface design | done | |
| 9 API | done | |
| 10 Web application | done | |
| 11 Assistant | partly checked | Live Claude path never called |
| 12 Guardrails | done | |
| 13 UJA case study | done | |
| 14 Tests and CI | done | |
| 15 Documentation | done | |
| 16 Learning guides | done | Personal study notes, kept out of the repository |
| 17 Execution log and commits | done | |
| 18 Acceptance and final report | done | |

## Phase log

### 0 Environment
- **Built:** portable PostgreSQL, Python and Node environments, six official and eight project skills, Power BI MCP.
- **Files:** `ENVIRONMENT_SETUP.md`, `.mcp.json`, `.claude/skills/`, `scripts/local_postgres.py`.
- **Decision:** PostgreSQL as a portable copy, because Docker needs administrator rights.

### 2 and 3 Data
- **Built:** download with checksums, pipeline, quarantine, quality report, notebook.
- **Files:** `scripts/download_data.py`, `etl/`, `config/business_rules.yaml`, `notebooks/01_exploratory_analysis.ipynb`.
- **Decisions:** the DOI in the brief is only a metadata record, so the script follows it to Harvard Dataverse. The donor
  code is not a person, so donor-level metrics are blocked. 10,289 orphan rows are quarantined.
- **Checked:** 10 of 10 reconciliation checks.

### 4 to 6 Warehouse, SQL, semantic layer
- **Built:** 7 dimensions, 2 facts, 1 bridge, three database roles, 20 questions, 21 metrics and 10 documented refusals.
- **Files:** `database/`, `semantic/`, `docs/SQL_ANALYSIS.md`.
- **Checked:** every metric against pandas, and with every allowed breakdown.

### 7 Power BI
- **Built:** PBIP project with 15 tables and 46 measures, generated from code.
- **Files:** `powerbi/`, `screenshots/powerbi/`.
- **Checked:** Microsoft schemas, model load, 63 values and 29 months against SQL. The campaign tooltip did not appear at
  first. Its type was wrong, and it now works.

### 8 to 10 API and web
- **Built:** 16 endpoints and eight pages, filters in the URL, evidence marks on every metric.
- **Files:** `backend/`, `frontend/`, `screenshots/web/`.
- **Checked:** 25 browser tests with accessibility rules, 11 component tests.

### 11 and 12 Assistant
- **Built:** typed plan, SQL compiled by code, SQL guard, number check, labelled demo mode, audit log, benchmark.
- **Files:** `ai/`, `docs/AI_EVALUATION.md`.
- **Checked:** 44 of 48 at first, 48 of 48 after fixes, demo mode only.

### 13 UJA case study
- **Built:** extraction from five public documents, SQL and Python analysis, separate Power BI report, written study.
- **Files:** `case-studies/uja/`.
- **Decision:** use the UJA-Federation column. The consolidated total includes donor-advised funds and is 4.6 times larger for grants.
- **Checked:** contributions match Form 990 to the nearest thousand dollars in four years, 96 DAX values match SQL.

### 14 Tests and delivery
- **Built:** CI with four jobs, Docker stack, secret scan.
- **Files:** `.github/workflows/ci.yml`, `docker-compose.yml`, `docker/`, `scripts/check_secrets.py`, `docs/TESTING.md`.
- **Checked:** 194 Python tests. CI passes on GitHub, including the full Docker stack. Its first run failed on eight
  accessibility tests, because the site's security policy blocked the way the test loaded its checker. The test was
  changed and the policy was kept.

## Remaining

1. Owner: the steps in [ENVIRONMENT_SETUP.md](ENVIRONMENT_SETUP.md#steps-only-you-can-do).
2. Optional: a second dataset with persistent donor IDs, to run the donor engine on real data.
