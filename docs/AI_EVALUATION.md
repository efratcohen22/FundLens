# AI Evaluation

## What was measured

| Run | Mode | Tuning set | Holdout set | Total | Median time |
|---|---|---:|---:|---:|---:|
| First | Demo (rules) | 21 of 22 | 23 of 26 | **44 of 48** | 23 ms |
| After fixes | Demo (rules) | 22 of 22 | 26 of 26 | 48 of 48 | 37 ms |
| Live Claude API | not run | | | | |

**These are not Claude results.** Demo mode plans with keyword rules. No API key was available, so the live path was
never called and its accuracy, speed and cost are unknown.

The first run is the fair estimate for new questions. After it, the holdout failures were used to improve the rules, so
the second run shows that the fixes work and nothing more. Raw files:
[`demo-first-run.json`](../ai/evaluation/results/demo-first-run.json), [`demo.json`](../ai/evaluation/results/demo.json).

### The four failures of the first run

| Question | Cause | Fix |
|---|---|---|
| q11, share of anonymous donations | The answer key was wrong: it did not cover all individual gifts, as the definition does | Corrected the key to match the definition |
| h11, days to reach the goal | No rule for "how many days" | Added a rule |
| h14, backers who supported Goteo before | No rule for that wording | Added a rule |
| h16, weakest month of 2018 | "Weakest" was not recognized as a ranking, and the question does not say "funding" | Added both to the rules |

In h11 and h14 demo mode gave a true figure for the wrong metric, which is worse than saying it did not understand.
Keyword rules do that. It is the main thing to watch in a live run, and the reason every answer names its metric.

## How it works

- 48 questions in [`questions.yaml`](../ai/evaluation/questions.yaml): values, periods, rankings, comparisons,
  definitions, unsupported metrics, injection attempts and off-topic questions.
- Expected values come from [`answer_key.py`](../ai/evaluation/answer_key.py), which reads the raw CSV files with pandas.
  It shares no code with the assistant, the semantic layer or the database.
- A question passes only if the status, metric, breakdown and value are all right.

## Guardrails and their tests

| Risk | Control | Test |
|---|---|---|
| Invented number | Every number in the wording must match the result at its printed precision. Otherwise a template replaces it | `test_invented_number_is_replaced` |
| Wrong or unsafe SQL | The model returns a typed plan. Code writes the SQL | `test_bad_model_plans_do_not_reach_the_database` |
| Write or data theft | Read-only role, `analytics` views only, 8-second limit | `test_database_role_refuses_without_any_guard` |
| Prompt injection | Input screen, and the question is sent as data. The controls above hold even if both fail | `test_screen_blocks` |
| Pretending to know | Unsupported metrics cannot be computed, by plan or by prompt | `test_model_cannot_unlock_an_unsupported_metric` |
| Private data sent out | Only aggregated rows leave the server | `test_only_aggregates_are_sent_to_the_model` |
| Outage | Falls back to demo mode with a visible label | `test_outage_falls_back_to_labelled_demo` |

The number check has a limit: a number can exist in the data and still be attached to the wrong thing. The benchmark
and the visible SQL are there to catch that.

## Run the live evaluation

```powershell
# Put ANTHROPIC_API_KEY in .env first. This costs money: two model calls for most of the 48 questions.
python -m ai.evaluation.run_benchmark --live
```

The result is saved separately with the model name, tokens and times. Report it next to the table above, not in place of it.
