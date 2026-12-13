"""One JSON line per question. No rows, no keys, no contact details."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from ai.guardrails.input_guard import redact
from ai.models import AssistantAnswer
from etl.config import ROOT

LOG_FILE = ROOT / "logs" / "assistant.jsonl"


def write_log(answer: AssistantAnswer, usage: dict[str, int], path: Path | None = None) -> None:
    path = path or LOG_FILE
    entry = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": answer.mode,
        "model": answer.model,
        "question": redact(answer.question),
        "status": answer.status,
        "intent": answer.plan.intent if answer.plan else None,
        "metrics": answer.plan.metrics if answer.plan else [],
        "sql_sha256": hashlib.sha256(answer.sql.encode()).hexdigest()[:16] if answer.sql else None,
        "row_count": len(answer.rows),
        "failed_checks": [c.name for c in answer.checks if not c.passed],
        "latency_ms": answer.latency_ms,
        "usage": usage,
    }
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
