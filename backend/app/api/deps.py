"""Shared request parameters."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy import Connection

from backend.app.core.db import get_connection
from backend.app.services.reference import filter_options
from semantic.engine import Filters

Db = Annotated[Connection, Depends(get_connection)]


def get_filters(
    db: Db,
    date_from: date | None = None,
    date_to: date | None = None,
    funding_type: Annotated[list[str] | None, Query(max_length=10)] = None,
    category: Annotated[list[str] | None, Query(max_length=30)] = None,
) -> Filters:
    """Unknown values are refused, so a typo never looks like "no funding"."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    options = filter_options(db)
    for name, chosen, known in (
        ("funding_type", funding_type, options.funding_types),
        ("category", category, options.categories),
    ):
        unknown = sorted(set(chosen or []) - set(known))
        if unknown:
            raise HTTPException(422, f"Unknown {name}: {', '.join(unknown)}")
    return Filters(
        date_from=date_from,
        date_to=date_to,
        funding_type=tuple(sorted(funding_type or [])),
        category=tuple(sorted(category or [])),
    )


ActiveFilters = Annotated[Filters, Depends(get_filters)]
