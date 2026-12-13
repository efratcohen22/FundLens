"""Alembic environment. The URL comes from .env, or from -x database=<name> in tests."""

from alembic import context
from sqlalchemy import create_engine, text

from database.models import Base
from etl.config import settings

SCHEMAS = ("warehouse", "ops")
target = context.config.attributes.get("database") or context.get_x_argument(
    as_dictionary=True
).get("database")


def include_name(name, type_, parent_names):
    return name in SCHEMAS if type_ == "schema" else True


engine = create_engine(settings.url(database=target))
with engine.connect() as connection:
    for schema in SCHEMAS:
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
    connection.commit()
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        include_schemas=True,
        include_name=include_name,
        version_table_schema="ops",
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()
