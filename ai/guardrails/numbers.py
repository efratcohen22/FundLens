"""Check that every number in a generated text exists in the query result."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any

# Optional currency, digits with separators, optional k/m/% suffix.
_NUMBER = re.compile(
    r"(?P<sign>(?<![\w\d.])-)?(?P<digits>\d[\d,]*(?:\.\d+)?)\s?(?P<suffix>%|(?:k|m|thousand|million)\b)?",
    re.I,
)
_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6}


def numbers_in(text: str) -> list[tuple[str, float, float, bool]]:
    """(text, value, tolerance, is_percent). Tolerance is half of the last printed digit."""
    found = []
    for match in _NUMBER.finditer(text):
        digits = match["digits"].rstrip(",").replace(",", "")
        suffix = (match["suffix"] or "").lower()
        scale = _SCALE.get(suffix, 1)
        decimals = len(digits.partition(".")[2])
        found.append((
            match[0].strip(), float(digits) * scale, 0.5 * 10**-decimals * scale + 1e-9, suffix == "%",
        ))  # fmt: skip
    return found


def unsupported_numbers(text: str, facts: Iterable[Any], allowed_text: str = "") -> list[str]:
    """Numbers in `text` that match no fact.

    A printed number matches when a fact rounds to it at the printed precision.
    Percentages are compared with ratio facts times 100. Numbers that already
    appear in `allowed_text` (the question, definitions, date range) are fine.
    """
    values: list[float] = []
    for fact in facts:
        if isinstance(fact, bool) or fact is None:
            continue
        if isinstance(fact, (int, float, Decimal)):
            values.append(abs(float(fact)))
        elif isinstance(fact, date):
            values += [fact.year, fact.month, fact.day]
        else:
            values += [value for _, value, _, _ in numbers_in(str(fact))]
    echoed = {value for _, value, _, _ in numbers_in(allowed_text)}

    missing = []
    for shown, value, tolerance, is_percent in numbers_in(text):
        candidates = [v * 100 for v in values if v <= 100] if is_percent else values
        if is_percent:
            candidates += values
        if value in echoed or any(abs(value - c) <= tolerance for c in candidates):
            continue
        missing.append(shown)
    return missing
