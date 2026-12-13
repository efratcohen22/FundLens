---
name: software-testing
description: Testing in FundLens. Use when adding or fixing tests, changing CI, deciding what to test for a change, or before claiming that something works.
---

# Testing in FundLens

## Guidelines
- Test the behavior that would hurt if it broke: totals, joins, permissions, refusals. Coverage is a hint, not the goal.
- Check a number against an independent calculation, never against the code that produced it.
- Use the real PostgreSQL. The database is not mocked, because roles, views and SQL are what needs testing.
- Only `tests/fixtures/donor_ledger.csv` is synthetic. It exists because the Goteo file has no donor identity. Never mix it with real results.
- Language model calls are stubbed. The live test needs `FUNDLENS_LIVE_AI=1` and the user's approval.

## Validation rules
| Change | Run |
|---|---|
| Python | `ruff check .`, `ruff format --check .`, `mypy`, `pytest` |
| Frontend | `npm run lint`, `npm test`, `npm run build` |
| Anything visible | `FUNDLENS_E2E=1 pytest tests/e2e` with the site running |
| Power BI | `python -m powerbi.validate_project --live` |
| UJA case study | `python case-studies/uja/analyze.py` |

- Report skipped tests as skipped, with the reason.
- In CI a missing database fails the job. It must not turn into a skip.

## Conventions
- Tests mirror the source folders. Names state the rule, such as `test_reader_cannot_write`.
