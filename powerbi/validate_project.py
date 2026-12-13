"""Check the Power BI project and reconcile DAX with SQL.

    python -m powerbi.validate_project            files and offline model
    python -m powerbi.validate_project --live     also query the model that is open and
                                                  refreshed in Power BI Desktop

Results go to powerbi/validation_report.json. A step that did not run is
reported as "not run", never as passed.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import requests
from jsonschema import Draft7Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7
from sqlalchemy import create_engine

from etl.config import settings
from powerbi.mcp_client import PowerBIMcp
from semantic.catalog import load_catalog
from semantic.engine import Filters, compile_query, metric_values, run_query

HERE = Path(__file__).parent
REPORT_FILE = HERE / "validation_report.json"
TOLERANCE = 1e-6


def check_schemas(root: Path = HERE) -> dict[str, Any]:
    """Validate every report file against Microsoft's published JSON schemas."""
    cache: dict[str, Any] = {}

    def fetch(url: str) -> Resource:
        if url not in cache:
            # Published schemas refer to "schema.embedded.json", which is not hosted.
            public = url.replace("schema.embedded.json", "schema.json")
            response = requests.get(public, timeout=60)
            response.raise_for_status()
            contents = response.json()
            contents.pop("$id", None)  # keep every local reference inside its own file
            cache[url] = DRAFT7.create_resource(contents)
        return cache[url]

    registry: Registry = Registry(retrieve=fetch)
    files, errors = 0, []
    for path in sorted([*root.rglob("*.json"), *root.rglob("*.pbir"), *root.rglob("*.pbip")]):
        data = json.loads(path.read_text("utf-8"))
        url = data.get("$schema") if isinstance(data, dict) else None
        if not url:
            continue
        files += 1
        validator = Draft7Validator({"$ref": url}, registry=registry)
        for error in validator.iter_errors(data):
            errors.append(f"{path.relative_to(root)} {list(error.path)}: {error.message[:200]}")
    return {"status": "failed" if errors else "passed", "files": files, "errors": errors}


def check_offline_model(mcp: PowerBIMcp, model: Path = HERE / "FundLens.SemanticModel") -> dict[str, Any]:
    folder = str((model / "definition").resolve())
    loaded = mcp.call("connection_operations", request={"operation": "ConnectFolder", "folderPath": folder})[
        "data"
    ]
    relations = mcp.call("relationship_operations", request={"operation": "List"})["data"]
    return {
        "status": "passed",
        "tables": loaded["tablesLoaded"],
        "measures": loaded["measuresLoaded"],
        "relationships": [
            f"{r['fromTable']}[{r['fromColumn']}] many-to-one {r['toTable']}[{r['toColumn']}], "
            f"{r['crossFilteringBehavior']}"
            for r in relations
        ],
    }


def dax_rows(mcp: PowerBIMcp, query: str) -> list[dict[str, Any]]:
    result = mcp.call(
        "dax_query_operations",
        request={"operation": "Execute", "query": query, "resultMode": "Inline", "maxRows": 5000},
    )
    data = result.get("data", result)
    rows = data.get("rows", data) if isinstance(data, dict) else data
    return [{k.rsplit("[", 1)[-1].rstrip("]"): v for k, v in row.items()} for row in rows]


def same(left: Any, right: Any) -> bool:
    if left is None or right is None:
        return left is None and right is None
    return abs(float(left) - float(right)) <= TOLERANCE * max(1.0, abs(float(right)))


def check_live_model(mcp: PowerBIMcp) -> dict[str, Any]:
    found = mcp.call("connection_operations", request={"operation": "ListLocalInstances"})["data"]
    if not found:
        return {"status": "not run", "reason": "No Power BI Desktop instance is open"}
    mcp.call(
        "connection_operations",
        request={"operation": "Connect", "connectionString": found[0]["connectionString"]},
    )

    metrics = [m for m in load_catalog().values() if m.dax]
    ids = [m.id for m in metrics]
    scenarios = {
        "no filter": ("", Filters()),
        "Education only": (
            "TREATAS ( { \"Education\" }, 'Campaign'[Category] )",
            Filters(category=("Education",)),
        ),
        "Live match-funding, 2018": (
            "TREATAS ( { \"Live match-funding\" }, 'Campaign'[Funding Type] ), "
            "FILTER ( ALL ( 'Date'[Date] ), 'Date'[Date] >= DATE ( 2018, 1, 1 ) "
            "&& 'Date'[Date] <= DATE ( 2018, 12, 31 ) )",
            Filters(date(2018, 1, 1), date(2018, 12, 31), ("Live match-funding",)),
        ),
    }
    comparisons: list[dict[str, Any]] = []
    engine = create_engine(settings.url(reader=True))
    with engine.connect() as connection:
        for scenario, (dax_filter, filters) in scenarios.items():
            columns = ", ".join(f'"{m.id}", [{m.name}]' for m in metrics)
            table = f"CALCULATETABLE ( ROW ( {columns} ), {dax_filter} )" if dax_filter else f"ROW ( {columns} )"  # fmt: skip
            dax = dax_rows(mcp, f"EVALUATE {table}")[0]
            sql = metric_values(connection, ids, filters)
            for metric in metrics:
                left, right = dax.get(metric.id), sql[metric.id]
                comparisons.append(
                    {
                        "scenario": scenario,
                        "metric": metric.name,
                        "dax": None if left is None else float(left),
                        "sql": None if right is None else float(right),
                        "match": same(left, right),
                    }
                )
        months = dax_rows(
            mcp,
            "EVALUATE SUMMARIZECOLUMNS ( 'Date'[Year Month], "
            "\"v\", [Total Collected Funding] ) ORDER BY 'Date'[Year Month]",
        )
        dax_months = {r["Year Month"]: r["v"] for r in months if r.get("v")}
        sql_months = {
            f"{r['month']:%Y-%m}": r["total_collected_funding"]
            for r in run_query(connection, compile_query(["total_collected_funding"], "month"))
        }
    month_gaps = [m for m in sql_months if not same(dax_months.get(m, 0), sql_months[m])]
    failed = [c for c in comparisons if not c["match"]]
    return {
        "status": "failed" if failed or month_gaps else "passed",
        "comparisons": len(comparisons),
        "mismatches": failed,
        "months_compared": len(sql_months),
        "month_mismatches": month_gaps,
        "values": comparisons,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    report: dict[str, Any] = {
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "report_schemas": check_schemas(),
    }
    with PowerBIMcp() as mcp:
        report["mcp_server"] = mcp.server["version"]
        report["offline_model"] = check_offline_model(mcp)
        report["live_dax_vs_sql"] = (
            check_live_model(mcp) if args.live else {"status": "not run", "reason": "--live not used"}
        )
    REPORT_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")
    for name in ("report_schemas", "offline_model", "live_dax_vs_sql"):
        part = report[name]
        print(f"{name}: {part['status']}", part.get("reason", ""))
        for key in ("errors", "mismatches", "month_mismatches"):
            for line in part.get(key, [])[:12]:
                print("  ", line)
    return int(any(report[n]["status"] == "failed" for n in ("report_schemas", "live_dax_vs_sql")))


if __name__ == "__main__":
    sys.exit(main())
