"""Rebuild the analytics and bi schemas and their read-only roles.

Views are "repeatable" objects: the SQL files are the single source of truth and
are re-applied after every migration, instead of being copied into migrations.
"""

from __future__ import annotations

from pathlib import Path

from psycopg import Cursor, sql
from sqlalchemy import Engine

from etl.config import settings

VIEW_DIR = Path(__file__).parent / "views"


def ensure_role(cursor: Cursor, name: str, password: str, schema: str) -> None:
    """Login role that can only SELECT from one schema, with server-side limits."""
    role, target = sql.Identifier(name), sql.Identifier(schema)
    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,))
    verb = sql.SQL("ALTER" if cursor.fetchone() else "CREATE")
    statements = [
        sql.SQL("{} ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD {}").format(
            verb, role, sql.Literal(password)
        ),
        sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(role),
        sql.SQL("ALTER ROLE {} SET search_path = {}").format(role, target),
        sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(target, role),
        sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(target, role),
    ]
    for statement in statements:
        cursor.execute(statement)


def apply_views(engine: Engine) -> None:
    """One transaction: readers see either the old views or the new ones."""
    connection = engine.raw_connection()
    try:
        with connection.cursor() as cursor:  # type: ignore[attr-defined]
            cursor.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
            for schema in ("bi", "analytics"):
                cursor.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            for schema in ("analytics", "bi"):
                cursor.execute(f"CREATE SCHEMA {schema}")
            for path in sorted(VIEW_DIR.glob("*.sql")):
                cursor.execute(path.read_text("utf-8"))
            ensure_role(cursor, settings.analytics_db_user, settings.analytics_db_password, "analytics")
            ensure_role(cursor, settings.bi_db_user, settings.bi_db_password, "bi")
            cursor.execute(
                sql.SQL("ALTER ROLE {} SET statement_timeout = '8s'").format(
                    sql.Identifier(settings.analytics_db_user)
                )
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    from sqlalchemy import create_engine

    apply_views(create_engine(settings.url()))
    print("views recreated")
