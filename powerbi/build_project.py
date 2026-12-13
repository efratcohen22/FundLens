"""Generate the editable Power BI project (PBIP) and the CSV sample data.

    python -m powerbi.build_project

Open powerbi/FundLens.pbip in Power BI Desktop afterwards. Close the project in
Desktop before running this script: it rewrites the model and report files.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

from etl.config import settings
from powerbi.build_model import build_model
from powerbi.build_report import build_report, layout_summary
from powerbi.model_spec import TABLES

SAMPLE = Path(__file__).parent / "sample-data"


def export_sample_data() -> int:
    """Export the bi views with the least-privileged BI role."""
    SAMPLE.mkdir(exist_ok=True)
    engine = create_engine(
        settings.url().set(username=settings.bi_db_user, password=settings.bi_db_password)
    )
    rows = 0
    with engine.connect() as connection:
        for table in TABLES:
            columns = ", ".join(c.source for c in table.columns)
            order = table.columns[0].source
            frame = pd.read_sql(
                text(f"SELECT {columns} FROM bi.{table.view} ORDER BY {order}"), connection
            )
            for column in table.columns:
                if column.type == "int":
                    frame[column.source] = frame[column.source].astype("Int64")
                if column.type == "datetime":
                    stamps = pd.to_datetime(frame[column.source], utc=True)
                    frame[column.source] = stamps.dt.strftime("%Y-%m-%dT%H:%M:%S")
            frame.to_csv(SAMPLE / f"{table.view}.csv", index=False, lineterminator="\n")
            rows += len(frame)
    return rows


def main() -> None:
    print(f"sample data: {export_sample_data():,} rows")
    measures = build_model(str(SAMPLE.resolve()) + "\\")
    print(f"semantic model: {len(TABLES) + 1} tables, {len(measures)} measures")
    build_report()
    print(f"report: {layout_summary()}")


if __name__ == "__main__":
    main()
