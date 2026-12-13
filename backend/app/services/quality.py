"""Pipeline monitoring. Not cached: an operator expects the current state."""

from __future__ import annotations

from sqlalchemy import Connection, text

from backend.app.schemas import (
    ColumnProfile,
    DataQuality,
    EtlRun,
    EtlStatus,
    QualityIssue,
    ReconciliationCheck,
)


def etl_status(db: Connection, limit: int = 10) -> EtlStatus:
    query = "SELECT * FROM analytics.v_etl_runs {} ORDER BY run_id DESC LIMIT :limit"
    runs = db.execute(text(query.format("")), {"limit": limit}).mappings()
    last = db.execute(text(query.format("WHERE status = 'success'")), {"limit": 1}).mappings().first()
    return EtlStatus(last_success=EtlRun(**last) if last else None, runs=[EtlRun(**r) for r in runs])


def data_quality(db: Connection) -> DataQuality:
    def rows(view: str, order: str) -> list[dict]:
        return [
            dict(r) for r in db.execute(text(f"SELECT * FROM analytics.{view} ORDER BY {order}")).mappings()
        ]

    return DataQuality(
        last_run=etl_status(db).last_success,
        issues=[
            QualityIssue(**r)
            for r in rows(
                "v_data_quality_issues",
                "array_position(ARRAY['error','warning','info'], severity::text), record_count DESC",
            )
        ],
        reconciliation=[ReconciliationCheck(**r) for r in rows("v_reconciliation", "check_name")],
        columns=[ColumnProfile(**r) for r in rows("v_column_profile", "completeness, column_name")],
    )
