---
name: ai-validation
description: Safety and evaluation of the FundLens Assistant. Use when changing anything in ai/, including prompts, the planner, guardrails or the benchmark, when adding a metric the assistant can use, or when reporting assistant accuracy.
---

# AI validation in FundLens

## Guidelines
- The model fills a typed `Plan`. It never writes SQL and never sees raw rows, donor data or credentials.
- The real security boundary is the read-only database role. `sql_guard` and the input screen are extra layers.
- Every number in a generated answer must exist in the query result. If not, the template wording replaces it.
- Do not ask the model to calculate. Pre-calculate facts in `_collect_facts`.
- An unsupported question gets a reason and the closest governed metric, not a guess.

## Validation rules
- `pytest tests/ai` passes, including injection, unsafe SQL and made-up numbers.
- `python -m ai.evaluation.run_benchmark` compares answers with `answer_key.py`, which uses pandas on the raw files and shares no code with the assistant.
- Add a benchmark question for every new capability. Holdout questions must not guide tuning. Once they do, say so in the report.
- Report demo and live results apart. Demo mode is rule-based and must never be called a Claude result.
- A live run costs money. Ask the user first.

## Conventions
- Prompts are files in `ai/prompts/`. The model name comes from `ANTHROPIC_MODEL`.
- The audit log holds the redacted question, plan and timings. No rows, no keys.
