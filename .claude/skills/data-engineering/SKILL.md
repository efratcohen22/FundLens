---
name: data-engineering
description: FundLens data pipeline. Use when changing anything in etl/, database/models, database/migrations, database/views or config/business_rules.yaml, when adding a source column, a warehouse table or a view, or when a load fails or stops reconciling.
---

# Data engineering in FundLens

## Guidelines
- `etl/extract.py` only reads text and checks the schema. All cleaning belongs in `etl/transform.py`, in pure functions that take and return data frames.
- A business rule (status names, gift bands, date windows) goes in `config/business_rules.yaml`, never in code.
- Never drop a row silently. Reject it with a reason code into the quarantine, or load it with a flag.
- Keep the grain of each table as written in its docstring in `database/models/__init__.py`.
- The load is a full refresh inside one transaction. Keep it that way: a failure must leave the old data in place.
- Schema change: edit the model, then `alembic revision --autogenerate -m "..."`, then read the migration before running it. Views are rebuilt on every load by `database/apply_views.py`; they are not in migrations.
- Aggregate facts to campaign grain before joining them to campaigns. A direct join multiplies goals and backers.

## Validation rules
- `python -m etl.pipeline --force` ends with status `success` and all ten reconciliation checks pass.
- Rows loaded plus rows quarantined equal rows extracted.
- `pytest tests/etl` passes. A new rule needs a test with a row that breaks it.
- The donor code must never be stored in the warehouse.

## Conventions
- Issue codes are upper case, such as `ORPHAN_CAMPAIGN`, with severity error, warning or info.
- Money is `Numeric(14, 2)` in EUR. Dates use `date_key` as yyyymmdd.
