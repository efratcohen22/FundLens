# FundLens: guide for AI assistants and new contributors

Fundraising analytics on the public Goteo crowdfunding dataset, plus a separate UJA case study. Read
`docs/ARCHITECTURE.md` first. The skills in `.claude/skills/` hold the detailed rules for each area.

## Rules that must not be broken

1. **Never present donor-level metrics for Goteo.** `D_USER` numbers runs of rows, not people. Retention, donor
   cohorts, RFM and lifetime value are "Not in the data".
2. **One definition per metric**, in `semantic/metrics/metrics.yaml`. Do not write a metric's SQL or DAX anywhere else.
3. **Do not edit generated files**: `powerbi/FundLens.*`, `case-studies/uja/powerbi/UJA-*`, `docs/DATA_QUALITY_REPORT.md`,
   `docs/SQL_ANALYSIS.md`, `docs/METRICS_GLOSSARY.md`, `docs/DATA_DICTIONARY.md`, `case-studies/uja/ANALYSIS.md`, the notebook.
4. **Keep Goteo (EUR) and UJA (USD) apart.** Never suggest affiliation with UJA.
5. **Never report a test, a screenshot or an accuracy figure that did not come from a real run.** Demo mode is not Claude.
6. Secrets stay in `.env`. Do not publish, deploy or make paid API calls without the owner's approval.

## Commands

| Task | Command |
|---|---|
| Start the portable database (Windows) | `python scripts/local_postgres.py start` |
| Download data, load | `python scripts/download_data.py`, `python -m etl.pipeline [--force]` |
| API, web | `uvicorn backend.app.main:app`, `npm run dev --prefix frontend` |
| Checks | `ruff check .`, `ruff format --check .`, `mypy`, `pytest` |
| Browser tests | `FUNDLENS_E2E=1 pytest tests/e2e` with the site running |
| Rebuild generated files | `python scripts/run_sql_analysis.py`, `scripts/build_reference_docs.py`, `scripts/build_eda_notebook.py`, `python -m powerbi.build_project` |
| Benchmark | `python -m ai.evaluation.run_benchmark` |

On Windows run Python with `-X utf8`.

## Style

- US English. Short comments that say why. Type hints everywhere in `etl`, `semantic`, `backend` and `ai`.
- Say "gift" or "backer", not "donor", unless a persistent identifier exists.
- Commit messages start with a verb and describe the result.
