from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from etl.config import settings


@pytest.fixture(autouse=True)
def no_paid_calls(monkeypatch, tmp_path):
    """Tests never use a configured key, and never write into the real log."""
    if os.getenv("FUNDLENS_LIVE_AI") != "1":
        monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr("ai.audit_log.LOG_FILE", tmp_path / "assistant.jsonl")


def _engine(**kwargs):
    engine = create_engine(settings.url(**kwargs))
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError:
        # In CI the database is required: a skipped suite must not look green.
        if os.getenv("CI"):
            raise
        pytest.skip("PostgreSQL is not running (python scripts/local_postgres.py start)")
    return engine


@pytest.fixture(scope="session")
def reader_engine():
    engine = _engine(reader=True)
    yield engine
    engine.dispose()


@pytest.fixture
def db(reader_engine):
    with reader_engine.connect() as connection:
        yield connection


@pytest.fixture
def owner_db():
    engine = _engine()
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()


@pytest.fixture
def api(reader_engine):
    from fastapi.testclient import TestClient

    from backend.app.core.cache import cache
    from backend.app.core.security import assistant_limit
    from backend.app.main import create_app

    cache.clear()
    assistant_limit._hits.clear()
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        yield client
