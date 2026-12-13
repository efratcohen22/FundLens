# Testing

## Results on December 13, 2026, Windows 11

| Suite | Command | Result |
|---|---|---|
| Python | `pytest --cov=etl --cov=semantic --cov=backend --cov=ai` | 194 passed, 2 skipped, 94% coverage |
| Browser, real stack | `pytest tests/e2e` with `FUNDLENS_E2E=1` | 25 passed |
| Frontend | `npm test --prefix frontend` | 11 passed |
| Types | `mypy`, `tsc --noEmit` | No errors |
| Lint | `ruff check .`, `npm run lint` | No errors |
| Power BI | `python -m powerbi.validate_project --live` | 63 values and 29 months match SQL |
| UJA report | `python case-studies/uja/validate_powerbi.py --live` | 96 values match SQL |
| UJA data | `python case-studies/uja/analyze.py` | 5 of 5 accounting checks |
| Assistant | `python -m ai.evaluation.run_benchmark` | See [AI_EVALUATION.md](AI_EVALUATION.md) |

The two skips are the paid live-API test and the browser file, which runs separately.

GitHub Actions repeats the Python, browser and frontend tests on Linux and builds the full Docker stack. All four jobs
pass. Power BI is checked only on Windows, by hand.

## What each part protects

| Folder | Protects |
|---|---|
| `tests/etl` | Cleaning rules, quarantine, reconciliation, no multiplied money, skipped reloads |
| `tests/analytics` | Each metric against separate pandas code, every metric with every breakdown, refusals, real donor metrics on a small synthetic ledger, the UJA figures |
| `tests/backend` | Filters, paging, errors, token, CORS, rate limit, clean logs |
| `tests/ai` | SQL guard, database permissions, invented numbers, outages, privacy of what is sent |
| `tests/e2e` | Every page in a real browser: accessibility, phone width, filters, keyboard, console errors |
| `frontend/src/*.test.tsx` | Formatting, and loading, empty and error states |

## Data used by the tests

The Python tests use the real warehouse. Pipeline tests load into a second database, `fundlens_test`.
`tests/fixtures/donor_ledger.csv` is the only made-up dataset: eight donors, used only for metrics that need a donor
identity. It never reaches the app.

## Screenshots

`python scripts/capture_screenshots.py` takes the images in `screenshots/web/` from the running site. The Power BI
images were captured from Power BI Desktop.
