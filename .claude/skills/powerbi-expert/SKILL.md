---
name: powerbi-expert
description: Power BI work in FundLens. Use when changing the semantic model, DAX, Power Query, report pages or theme under powerbi/ or case-studies/uja/powerbi, or when validating DAX against SQL.
---

# Power BI in FundLens

## Guidelines
- The project files are generated. Edit `powerbi/model_spec.py`, `powerbi/build_report.py` or the metric catalog, then run `python -m powerbi.build_project`. Changes made by hand in the TMDL or PBIR files are lost on the next build.
- Close Power BI Desktop before building.
- Business measures come from `semantic/metrics/metrics.yaml`. Add a helper to `extra_measures()` only when it is not a metric.
- Keep the model a star: single-direction relationships from dimensions to facts. Use `CROSSFILTER` inside one measure when the SDG bridge needs both directions.
- Use `DIVIDE`, never `/`, for ratios. A ratio with no denominator is blank.
- Do not name a table `Source`. It clashes with the step of that name in Power Query and causes a cyclic reference.
- For a report-page tooltip the `visualTooltip` type is `Canvas`.

## Validation rules
- `python -m powerbi.validate_project` passes the Microsoft JSON schemas and loads the model.
- With the project open and refreshed in Desktop, `--live` compares every metric with SQL and reports no mismatch.
- Look at each changed page in Desktop. A valid file can still be a bad page.

## Conventions
- Measures live in `Key Measures`, in display folders. Names are in plain English with no prefixes.
- Never publish a PBIX or claim one exists unless it was exported from Desktop.
- Goteo (EUR) and UJA (USD) stay in separate projects.
