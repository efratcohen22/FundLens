"""Second line of defence in front of the database.

SQL comes from the semantic engine, never from the model, and it runs as a role
that can only read the analytics schema. This guard still parses every statement,
so a future bug in the engine cannot turn into an unsafe query.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

ALLOWED_VIEWS = {"v_donations", "v_campaigns", "v_campaign_sdg"}
MAX_LENGTH = 6000
# Everything the semantic engine needs. New functions must be added on purpose.
ALLOWED_FUNCTIONS = (
    exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max, exp.Coalesce, exp.Nullif, exp.Round, exp.Ceil,
    exp.RowNumber, exp.PercentileCont, exp.Cast, exp.Any, exp.And, exp.Or, exp.Case, exp.If, exp.Greatest,
)  # fmt: skip


class UnsafeSql(ValueError):
    """The statement broke a guard rule and was not executed."""


def check_sql(sql: str) -> exp.Select:
    """Return the parsed query, or raise with the first rule it breaks."""
    if len(sql) > MAX_LENGTH:
        raise UnsafeSql("Statement is too long")
    if "--" in sql or "/*" in sql:
        raise UnsafeSql("Comments are not allowed")
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except SqlglotError as error:
        raise UnsafeSql("Statement could not be parsed") from error
    if len(statements) != 1 or statements[0] is None:
        raise UnsafeSql("Exactly one statement is allowed")
    query = statements[0]
    if not isinstance(query, exp.Select):
        raise UnsafeSql("Only SELECT is allowed")

    for node in query.walk():
        if isinstance(node, (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock)) and not isinstance(
            node, exp.Query
        ):
            raise UnsafeSql(f"{type(node).__name__} is not allowed")
        if isinstance(node, (exp.With, exp.SetOperation, exp.Join, exp.Lateral)):
            raise UnsafeSql(f"{type(node).__name__} is not allowed")
        if isinstance(node, exp.Table):
            if not isinstance(node.this, exp.Identifier):
                raise UnsafeSql("Table functions are not allowed")
            if node.catalog or node.db != "analytics" or node.name not in ALLOWED_VIEWS:
                raise UnsafeSql(f"{node.sql()} is not an allowed view")
        if isinstance(node, exp.Func) and not isinstance(node, ALLOWED_FUNCTIONS):
            raise UnsafeSql(f"Function {node.sql_name()} is not allowed")
    if not query.find(exp.Table):
        raise UnsafeSql("The query must read an analytical view")
    if query.args.get("group") and not query.args.get("limit"):
        raise UnsafeSql("Grouped queries need a row limit")
    return query
