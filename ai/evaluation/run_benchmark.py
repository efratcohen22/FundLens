"""Run the benchmark and record what actually happened.

    python -m ai.evaluation.run_benchmark            # demo mode, free
    python -m ai.evaluation.run_benchmark --live     # Claude, costs money, needs ANTHROPIC_API_KEY

A question passes only if status, metric, dimension and value are all right.
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import create_engine

from ai.assistant import ask, filter_values, is_live
from ai.claude_client import ClaudeClient
from ai.evaluation.answer_key import key
from ai.models import AssistantAnswer, Plan
from etl.config import settings
from semantic.engine import format_value

HERE = Path(__file__).parent
RESULTS = HERE / "results"


def grade(item: dict[str, Any], answer: AssistantAnswer, truth: dict[str, Any]) -> dict[str, bool]:
    plan = answer.plan or Plan(intent="out_of_scope")
    checks = {"status": answer.status == item.get("status", "answered")}
    if item.get("intent"):
        checks["intent"] = plan.intent == item["intent"]
    if item.get("metric"):
        checks["metric"] = bool(plan.metrics) and plan.metrics[0] == item["metric"]
    if item.get("key"):
        expected = truth[item["key"]]
        group, value = expected if isinstance(expected, tuple) else (None, expected)
        shown = format_value(value, item["unit"])
        text = " ".join([answer.direct_answer, *answer.evidence])
        checks["dimension"] = plan.dimension == item.get("dimension")
        checks["value"] = shown in text
        if group:
            checks["group"] = group in answer.direct_answer
    return checks


def run(live: bool) -> dict[str, Any]:
    items = yaml.safe_load((HERE / "questions.yaml").read_text("utf-8"))["questions"]
    truth = key()
    results, usage = [], {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cache_read": 0}
    with create_engine(settings.url(reader=True)).connect() as db:
        values = filter_values(db)
        for item in items:
            if live:
                model = ClaudeClient(values)
                answer = ask(db, item["question"], model=model)
                usage = {k: usage[k] + model.usage[k] for k in usage}
            else:
                answer = _ask_demo(db, item["question"])
            checks = grade(item, answer, truth)
            results.append({
                "id": item["id"], "set": item["set"], "question": item["question"], "mode": answer.mode,
                "passed": all(checks.values()), "checks": checks, "status": answer.status,
                "answer": answer.direct_answer, "latency_ms": answer.latency_ms,
            })  # fmt: skip
            db.rollback()
    latencies = [r["latency_ms"] for r in results]
    summary = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "live" if live else "demo",
        "model": settings.anthropic_model if live else None,
        "questions": len(results),
        "passed": sum(r["passed"] for r in results),
        "by_set": {
            name: {"passed": sum(r["passed"] for r in results if r["set"] == name),
                   "questions": sum(r["set"] == name for r in results)}
            for name in ("tune", "holdout")
        },
        "latency_ms": {"median": statistics.median(latencies), "max": max(latencies)},
        "usage": usage if live else None,
    }  # fmt: skip
    return {"summary": summary, "results": results}


def _ask_demo(db: Any, question: str) -> AssistantAnswer:
    """Force demo mode even if a key is configured."""
    saved, settings.anthropic_api_key = settings.anthropic_api_key, ""
    try:
        return ask(db, question)
    finally:
        settings.anthropic_api_key = saved


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--label", default="", help="suffix for the result file")
    args = parser.parse_args()
    if args.live and not is_live():
        raise SystemExit("--live needs ANTHROPIC_API_KEY in .env")
    report = run(args.live)
    RESULTS.mkdir(exist_ok=True)
    name = "-".join(p for p in ("live" if args.live else "demo", args.label) if p)
    (RESULTS / f"{name}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(json.dumps(report["summary"], indent=2))
    for row in report["results"]:
        if not row["passed"]:
            print(f"FAIL {row['id']} {row['question']}\n     {row['checks']}\n     {row['answer']}")


if __name__ == "__main__":
    main()
