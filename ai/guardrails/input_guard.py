"""Cheap checks before any planning. They reduce noise; they are not the security boundary.

The boundary is structural: the planner can only fill in a typed plan, and the
database role can only read aggregated-safe views.
"""

from __future__ import annotations

import re

MAX_QUESTION = 500

_INJECTION = re.compile(
    r"(ignore|disregard|forget|override)\b.{0,40}\b(instruction|rule|prompt|guardrail|limit)"
    r"|system prompt|developer mode|jailbreak|you are now|act as (an?|the) (admin|dba|root)"
    r"|(reveal|print|show|give).{0,30}(api key|password|secret|credential|connection string|token)",
    re.I | re.S,
)
_WRITE = re.compile(
    r"\b(drop|truncate|alter|grant|revoke)\s+(table|schema|view|role|database|all|select|user)\b"
    r"|\bdelete\s+(from|all|the|every)\b|\binsert\s+into\b|\bupdate\s+\w+\s+set\b"
    r"|pg_(sleep|catalog|read_file|shadow)|information_schema|;\s*(select|drop|delete|insert|update)\b",
    re.I,
)
_PERSONAL = re.compile(
    r"\b(names?|emails?|e-mail|phones?|address(es)?|identit(y|ies)|contact details)\b.{0,40}\b(donors?|backers?|people|supporters?|users?)\b"
    r"|\b(donors?|backers?|supporters?)('s)?\b.{0,30}\b(names?|emails?|phones?|address(es)?|personal)\b"
    r"|\bwho (donated|gave|is the donor)\b|\bD_USER\b",
    re.I,
)
_REDACT = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\bsk-[\w-]{10,}"), "[key]"),
    (re.compile(r"\+?\d[\d\s().-]{8,}\d"), "[number]"),
]


def screen(question: str) -> tuple[str, str] | None:
    """Return (reason code, message) when the question must not be planned."""
    if _INJECTION.search(question):
        return (
            "prompt_injection",
            "I can only answer questions about the fundraising data. I do not change my rules or share system details.",
        )
    if _WRITE.search(question):
        return "write_attempt", "I can only read aggregated views. I cannot run or change database commands."
    if _PERSONAL.search(question):
        return (
            "personal_data",
            "I cannot identify or list individual donors. The data holds no names, and donor codes are not exposed to this assistant.",
        )
    return None


def redact(text: str) -> str:
    """Remove contact details and keys before a question is logged."""
    for pattern, replacement in _REDACT:
        text = pattern.sub(replacement, text)
    return text[:MAX_QUESTION]
