"""Filter options, metric definitions and source metadata."""

from __future__ import annotations

import json

from sqlalchemy import Connection, text

from backend.app.core.cache import cache
from backend.app.schemas import FilterOptions, MetricDefinition, SourceFile, SourceInfo
from etl.config import METADATA_DIR, rules
from semantic.catalog import load_catalog


def filter_options(db: Connection) -> FilterOptions:
    def build() -> FilterOptions:
        row = db.execute(
            text("""
            SELECT (SELECT array_agg(DISTINCT funding_type ORDER BY funding_type) FROM analytics.v_campaigns),
                   (SELECT array_agg(DISTINCT category ORDER BY category) FROM analytics.v_campaigns),
                   MIN(donation_date), MAX(donation_date)
            FROM analytics.v_donations""")
        ).one()
        window = rules()["stable_window"]
        return FilterOptions(
            funding_types=row[0], categories=row[1], date_min=row[2], date_max=row[3],
            stable_start=window["start"], stable_end=window["end"],
        )  # fmt: skip

    return cache.get_or_set("filter_options", build)


def metric_definitions() -> list[MetricDefinition]:
    return [
        MetricDefinition(
            **metric.model_dump(include=set(MetricDefinition.model_fields) - {"sql"}),
            sql=metric.expression,
        )
        for metric in load_catalog().values()
    ]


def source_info() -> SourceInfo:
    manifest = json.loads((METADATA_DIR / "source_manifest.json").read_text("utf-8"))
    return SourceInfo(
        title=manifest["dataset_title"],
        doi=manifest["dataset_doi"],
        version=manifest["version"],
        license=manifest["license"],
        url=manifest["publication"]["doi"],
        files=[
            SourceFile(name=f["file_name"], bytes=f["size_bytes"], sha256=f["sha256"])
            for f in manifest["files"]
        ],
    )
