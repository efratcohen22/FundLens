"""Read-only database access. The API never holds the owner password in a connection."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Connection, Engine, create_engine

from etl.config import settings


@lru_cache
def reader_engine() -> Engine:
    return create_engine(settings.url(reader=True), pool_size=5, max_overflow=5, pool_pre_ping=True)


def get_connection() -> Iterator[Connection]:
    with reader_engine().connect() as connection:
        yield connection
