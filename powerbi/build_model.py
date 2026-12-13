"""Write the semantic model as TMDL, plus readable copies of the DAX and M code."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from pathlib import Path

from powerbi.model_spec import (
    EUR,
    FORMATS,
    INT,
    RELATIONSHIPS,
    TABLES,
    Measure,
    Table,
    extra_measures,
)
from semantic.catalog import load_catalog

HERE = Path(__file__).parent
MODEL = HERE / "FundLens.SemanticModel"
MEASURES = "Key Measures"
TMDL_TYPE = {
    "int": "int64", "money": "decimal", "number": "double", "text": "string",
    "date": "dateTime", "datetime": "dateTime", "bool": "boolean",
}  # fmt: skip
M_TYPE = {
    "int": "Int64.Type", "money": "Currency.Type", "number": "type number", "text": "type text",
    "date": "type date", "datetime": "type datetime", "bool": "type logical",
}  # fmt: skip
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric"


def guid(name: str) -> str:
    """Stable IDs, so rebuilding does not create noise in Git."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"fundlens/{name}"))


def q(name: str) -> str:
    return f"'{name}'" if not name.isidentifier() else name


def indent(text: str, tabs: int) -> str:
    return "\n".join("\t" * tabs + line if line else line for line in text.splitlines())


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", "utf-8", newline="\n")


def write_json(path: Path, data: object) -> None:
    write(path, json.dumps(data, indent=2, ensure_ascii=False))


PARAMETERS = {
    "DataMode": ("CSV", ["PostgreSQL", "CSV"],
                 "PostgreSQL reads the live warehouse. CSV reads powerbi/sample-data, no database needed."),
    "ServerName": ("127.0.0.1:5544", None, "PostgreSQL host and port"),
    "DatabaseName": ("fundlens", None, "PostgreSQL database"),
    "SampleFolder": ("C:\\FundLens\\powerbi\\sample-data\\", None,
                     "Folder with the CSV export, ending in a backslash. Used only in CSV mode."),
}  # fmt: skip

LOAD_TABLE = """\
(viewName as text) as table =>
let
    // Both modes expose the same columns, so every table query below is identical.
    FromWarehouse = () =>
        PostgreSQL.Database(ServerName, DatabaseName, [CommandTimeout = #duration(0, 0, 2, 0)])
            {[Schema = "bi", Item = viewName]}[Data],
    FromCsv = () =>
        let
            Source = Csv.Document(
                File.Contents(SampleFolder & viewName & ".csv"),
                [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
            ),
            Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
            BlankToNull = Table.ReplaceValue(
                Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)
            )
        in
            BlankToNull,
    Result = if DataMode = "PostgreSQL" then FromWarehouse() else FromCsv()
in
    Result"""


def table_query(table: Table) -> str:
    """Select, type and rename. All three steps fold to SQL in PostgreSQL mode."""
    names = ", ".join(f'"{c.source}"' for c in table.columns)
    types = ",\n            ".join(f'{{"{c.source}", {M_TYPE[c.type]}}}' for c in table.columns)
    renames = ",\n            ".join(f'{{"{c.source}", "{c.name}"}}' for c in table.columns)
    return f"""\
let
    Source = LoadTable("{table.view}"),
    Selected = Table.SelectColumns(Source, {{{names}}}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {{
            {types}
        }},
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {{
            {renames}
        }}
    )
in
    Renamed"""


def table_tmdl(table: Table, query: str) -> str:
    out = [f"/// {table.description}", f"table {q(table.name)}",
           f"\tlineageTag: {guid(table.name)}"]  # fmt: skip
    if table.hidden:
        out.append("\tisHidden")
    if table.is_date:
        out.append("\tdataCategory: Time")
    for col in table.columns:
        out.append("")
        if col.description:
            out.append(f"\t/// {col.description}")
        out += [f"\tcolumn {q(col.name)}", f"\t\tdataType: {TMDL_TYPE[col.type]}"]
        if table.is_date and col.name == "Date":
            out.append("\t\tisKey")
        if col.hidden:
            out.append("\t\tisHidden")
        fmt = col.fmt or ("0" if col.type == "int" else None)
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        out.append(f"\t\tlineageTag: {guid(table.name + '/' + col.name)}")
        if col.category:
            out.append(f"\t\tdataCategory: {col.category}")
        out += ["\t\tsummarizeBy: none", f"\t\tsourceColumn: {col.name}"]
        if col.sort_by:
            out.append(f"\t\tsortByColumn: {q(col.sort_by)}")
        out += ["", "\t\tannotation SummarizationSetBy = User"]
    for name, levels in table.hierarchies.items():
        out += ["", f"\thierarchy {q(name)}",
                f"\t\tlineageTag: {guid(table.name + '/h/' + name)}"]  # fmt: skip
        for level in levels:
            out += ["", f"\t\tlevel {q(level.replace(' Number', ''))}",
                    f"\t\t\tlineageTag: {guid(table.name + '/h/' + name + level)}",
                    f"\t\t\tcolumn: {q(level)}"]  # fmt: skip
    out += ["", f"\tpartition {q(table.name)} = m", "\t\tmode: import", "\t\tsource =",
            indent(query, 4)]  # fmt: skip
    return "\n".join(out)


def all_measures() -> list[Measure]:
    measures = [
        Measure(m.name, m.dax, FORMATS[m.unit], f"Metrics\\{m.group}",
                f"{m.definition} Limits: {m.limitations}")
        for m in load_catalog().values() if m.dax
    ]  # fmt: skip
    return measures + extra_measures()


def measures_tmdl(measures: list[Measure]) -> str:
    out = ["/// All measures. The table itself holds no data.", f"table {q(MEASURES)}",
           f"\tlineageTag: {guid(MEASURES)}"]  # fmt: skip
    for m in measures:
        out += ["", f"\t/// {m.description}"]
        if "\n" in m.dax:
            out += [f"\tmeasure {q(m.name)} =", indent(m.dax, 4)]
        else:
            out.append(f"\tmeasure {q(m.name)} = {m.dax}")
        if m.fmt:
            out.append(f"\t\tformatString: {m.fmt}")
        if m.hidden:
            out.append("\t\tisHidden")
        out += [f"\t\tdisplayFolder: {m.folder}", f"\t\tlineageTag: {guid('m/' + m.name)}"]
    out += ["", "\tcolumn Placeholder", "\t\tdataType: string", "\t\tisHidden",
            f"\t\tlineageTag: {guid(MEASURES + '/Placeholder')}", "\t\tsummarizeBy: none",
            "\t\tsourceColumn: Placeholder", "",
            f"\tpartition {q(MEASURES)} = m", "\t\tmode: import", "\t\tsource =",
            indent("let\n    Source = #table(type table [Placeholder = text], {})\nin\n    Source", 4)]  # fmt: skip
    return "\n".join(out)


def shared_expressions(sample_folder: str) -> dict[str, str]:
    out = {}
    for name, (default, allowed, description) in PARAMETERS.items():
        value = sample_folder if name == "SampleFolder" else default
        options = f", List={{{', '.join(json.dumps(a) for a in allowed)}}}" if allowed else ""
        out[name] = "\n".join([f"/// {description}",
                f'expression {name} = "{value}" meta [IsParameterQuery=true{options}, '
                f'Type="Text", IsParameterQueryRequired=true]',
                f"\tlineageTag: {guid('p/' + name)}", "",
                "\tannotation PBI_ResultType = Text", ""])  # fmt: skip
    out["LoadTable"] = "\n".join(["/// Reads one bi view from PostgreSQL, or its CSV export.", "expression LoadTable =",
            indent(LOAD_TABLE, 2), f"\tlineageTag: {guid('LoadTable')}", "",
            "\tannotation PBI_ResultType = Function"])  # fmt: skip
    return out


def write_model(
    model: Path, name: str, tables: list[Table], relationships: list[tuple[str, str, str, str]],
    measures: list[Measure], expressions: dict[str, str], query: Callable[[Table], str] = table_query,
    logical_id: str = "SemanticModel",
) -> None:  # fmt: skip
    """Write one semantic model folder. `expressions` maps a shared query name to its TMDL."""
    definition = model / "definition"
    for old in definition.rglob("*.tmdl"):
        old.unlink()
    write_json(model / "definition.pbism", {
        "$schema": f"{SCHEMAS}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {},
    })  # fmt: skip
    write_json(model / ".platform", {
        "$schema": f"{SCHEMAS}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": name},
        "config": {"version": "2.0", "logicalId": guid(logical_id)},
    })  # fmt: skip
    write(definition / "database.tmdl", "database\n\tcompatibilityLevel: 1600")
    names = [t.name for t in tables] + [MEASURES]
    order = json.dumps([*expressions, *names])
    refs = "\n".join(f"ref table {q(n)}" for n in names)
    write(
        definition / "model.tmdl",
        f"""\
model Model
\tculture: en-US
\tdefaultPowerBIDataSourceVersion: powerBI_V3
\tdiscourageImplicitMeasures
\tsourceQueryCulture: en-US

\tannotation PBI_QueryOrder = {order}

\tannotation __PBI_TimeIntelligenceEnabled = 0

{refs}
""",
    )
    if expressions:
        write(definition / "expressions.tmdl", "\n".join(expressions.values()))
    write(definition / "relationships.tmdl", "\n\n".join(
        f"relationship {guid(f'{a}.{b}->{c}')}\n\tfromColumn: {q(a)}.{q(b)}\n\ttoColumn: {q(c)}.{q(d)}"
        for a, b, c, d in relationships
    ))  # fmt: skip
    for table in tables:
        write(definition / "tables" / f"{table.name}.tmdl", table_tmdl(table, query(table)))
    write(definition / "tables" / f"{MEASURES}.tmdl", measures_tmdl(measures))


def build_model(sample_folder: str) -> list[Measure]:
    measures = all_measures()
    write_model(MODEL, "FundLens", TABLES, RELATIONSHIPS, measures, shared_expressions(sample_folder))
    # Readable copies for reviewers who do not open Power BI.
    write(HERE / "dax" / "measures.dax", "\n\n".join(
        f"// {m.folder}: {m.description}\n{m.name} =\n{m.dax}" for m in measures
    ))  # fmt: skip
    write(HERE / "power-query" / "LoadTable.pq", LOAD_TABLE)
    for table in TABLES:
        write(HERE / "power-query" / f"{table.name.replace(' ', '_')}.pq", table_query(table))
    return measures


__all__ = ["EUR", "INT", "MEASURES", "SCHEMAS", "build_model", "guid", "write", "write_json", "write_model"]
