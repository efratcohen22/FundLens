"""Check the UJA Power BI project: file schemas, model load, and DAX against SQL.

python case-studies/uja/validate_powerbi.py          files and model only
python case-studies/uja/validate_powerbi.py --live   also compares every yearly value;
                                                     open the project in Power BI Desktop first
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from analyze import connect

from powerbi.mcp_client import PowerBIMcp
from powerbi.validate_project import check_offline_model, check_schemas, dax_rows, same

PROJECT = HERE / "powerbi"
SQL = {  # DAX measure -> SQL on the same CSV files
    "Contributions": "SELECT fiscal_year, contributions FROM form_990",
    "Surplus": "SELECT fiscal_year, total_revenue - total_expenses FROM form_990",
    "Net Assets": "SELECT fiscal_year, net_assets FROM form_990",
    "Contributions Growth": "SELECT fiscal_year, 1.0 * contributions / LAG(contributions) "
                            "OVER (ORDER BY fiscal_year) - 1 FROM form_990",
    "Outside Contributions": "SELECT fiscal_year, contributions - from_related FROM audit",
    "Underlying Giving": "SELECT fiscal_year, contributions - from_related - israel_emergency FROM audit",
    "Annual Giving": "SELECT fiscal_year, annual_giving FROM audit",
    "Bequests": "SELECT fiscal_year, bequests FROM audit",
    "Grants": "SELECT fiscal_year, grants FROM audit",
    "Program Share": "SELECT fiscal_year, 1.0 * program / expenses FROM audit",
    "Cents to Raise a Dollar": "SELECT fiscal_year, 100.0 * fundraising / (contributions - from_related) FROM audit",
    "Cents Without Emergency": "SELECT fiscal_year, 100.0 * fundraising "
                               "/ (contributions - from_related - israel_emergency) FROM audit",
    "Consolidated Grants": "SELECT fiscal_year, amount_usd FROM audited_lines "
                           "WHERE line_key = 'grants' AND scope = 'Consolidated total'",
}  # fmt: skip


def check_live(mcp: PowerBIMcp) -> dict[str, Any]:
    found = mcp.call("connection_operations", request={"operation": "ListLocalInstances"})["data"]
    if len(found or []) != 1:
        return {
            "status": "not run",
            "reason": f"{len(found or [])} Power BI Desktop instances are open, need 1",
        }
    mcp.call("connection_operations",
             request={"operation": "Connect", "connectionString": found[0]["connectionString"]})  # fmt: skip
    columns = ", ".join(f'"{name}", [{name}]' for name in SQL)
    rows = dax_rows(mcp, f"EVALUATE ADDCOLUMNS ( VALUES ( 'Fiscal Year'[Year Number] ), {columns} )")
    dax = {int(r["Year Number"]): r for r in rows}
    connection, compared, gaps = connect(), 0, []
    for name, sql in SQL.items():
        for year, value in connection.execute(sql):
            compared += 1
            if not same(dax[year].get(name), None if pd.isna(value) else value):
                gaps.append({"measure": name, "year": year, "dax": dax[year].get(name), "sql": value})
    return {"status": "failed" if gaps else "passed", "comparisons": compared, "mismatches": gaps}


def main() -> int:
    report: dict[str, Any] = {"report_schemas": check_schemas(PROJECT)}
    with PowerBIMcp() as mcp:
        report["offline_model"] = check_offline_model(mcp, PROJECT / "UJA-Case-Study.SemanticModel")
        report["live_dax_vs_sql"] = (
            check_live(mcp) if "--live" in sys.argv else {"status": "not run", "reason": "--live not used"}
        )
    target = PROJECT / "validation_report.json"
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False)[:3000])
    return int(any(part["status"] == "failed" for part in report.values()))


if __name__ == "__main__":
    sys.exit(main())
