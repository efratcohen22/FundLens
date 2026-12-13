"""Run the whole pipeline: python -m etl.pipeline [--force] [--database NAME]"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from database.apply_views import apply_views
from etl import quality
from etl.config import PROCESSED_DIR, QUARANTINE_DIR, ROOT, settings
from etl.extract import extract, source_fingerprint, verify_checksums
from etl.load import load_quality, load_warehouse
from etl.transform import transform
from semantic.catalog import load_catalog

log = logging.getLogger("fundlens.etl")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "event": record.getMessage(),
            **getattr(record, "data", {}),
        }
        return json.dumps(entry, default=str)


def event(name: str, **data) -> None:
    log.info(name, extra={"data": data})


def migrate(database: str | None) -> None:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "database" / "migrations"))
    config.attributes["database"] = database
    command.upgrade(config, "head")


def run(force: bool = False, database: str | None = None, reports: bool = True) -> str:
    """Returns "success" or "skipped". Any failure is recorded in ops.etl_runs and raised."""
    started = time.perf_counter()
    verify_checksums()
    migrate(database)
    engine = create_engine(settings.url(database=database))
    fingerprint = source_fingerprint()

    with engine.begin() as connection:
        last = connection.execute(
            text(
                "SELECT source_fingerprint FROM ops.etl_runs WHERE status = 'success' "
                "ORDER BY run_id DESC LIMIT 1"
            )
        ).scalar()
        run_id = connection.execute(
            text(
                "INSERT INTO ops.etl_runs (started_at, status, source_fingerprint) "
                "VALUES (clock_timestamp(), 'running', :f) RETURNING run_id"
            ),
            {"f": fingerprint},
        ).scalar_one()

    def finish(status: str, **counts) -> None:
        values = {"extracted": None, "loaded": None, "quarantined": None, "error": None, **counts}
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE ops.etl_runs SET status = :status, finished_at = clock_timestamp(), "
                    "rows_extracted = :extracted, rows_loaded = :loaded, "
                    "rows_quarantined = :quarantined, error = :error WHERE run_id = :run_id"
                ),
                {"status": status, "run_id": run_id, **values},
            )

    try:
        status, counts = "skipped", {}
        if last == fingerprint and not force:
            event("source unchanged, load skipped", run_id=run_id)
        else:
            raw = extract()
            event("extracted", donations=len(raw.donations), campaigns=len(raw.campaigns))
            clean = transform(raw)
            event(
                "transformed",
                loaded=len(clean.donations),
                quarantined=len(clean.quarantine),
                donor_id_scope=clean.donor_id_scope,
            )
            profile = quality.profile_columns(raw)
            checks = quality.reconcile(raw, clean)
            failed = checks.loc[~checks["passed"], "check_name"].tolist()
            if failed:
                raise RuntimeError(f"reconciliation failed: {failed}")
            with engine.begin() as connection:
                loaded = load_warehouse(connection, clean, run_id)
                load_quality(connection, run_id, clean.issues, profile, checks)
            event("loaded", fact_rows=loaded, reconciliation_checks=len(checks))
            if reports:
                clean.donations.to_csv(PROCESSED_DIR / "donations_clean.csv", index=False)
                clean.campaigns.to_csv(PROCESSED_DIR / "campaigns_clean.csv", index=False)
                clean.quarantine.to_csv(QUARANTINE_DIR / "donations_rejected.csv", index=False)
                quality.write_report(raw, clean, profile, checks)
            status = "success"
            counts = {
                "extracted": len(raw.donations),
                "loaded": loaded,
                "quarantined": len(clean.quarantine),
            }
        # The catalog and the views can change even when the source does not.
        with engine.begin() as connection:
            connection.exec_driver_sql("TRUNCATE ops.metric_definitions")
            for metric in load_catalog().values():
                connection.execute(
                    text("INSERT INTO ops.metric_definitions VALUES (:i, :n, :s, :d)"),
                    {
                        "i": metric.id,
                        "n": metric.name,
                        "s": metric.status,
                        "d": metric.model_dump_json(),
                    },
                )
        apply_views(engine)
        finish(status, **counts)
    except Exception as exc:
        finish("failed", error=f"{type(exc).__name__}: {exc}"[:2000])
        log.error("run failed", extra={"data": {"run_id": run_id, "error": str(exc)}})
        raise
    finally:
        engine.dispose()
    event("finished", run_id=run_id, status=status, seconds=round(time.perf_counter() - started, 2))
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="reload even if nothing changed")
    parser.add_argument("--database", help="target database (default: from .env)")
    args = parser.parse_args()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    run(force=args.force, database=args.database)
    return 0


if __name__ == "__main__":
    sys.exit(main())
