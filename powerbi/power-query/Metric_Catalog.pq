let
    Source = LoadTable("metric_catalog"),
    Selected = Table.SelectColumns(Source, {"metric_id", "name", "status", "definition", "limitations"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"metric_id", type text},
            {"name", type text},
            {"status", type text},
            {"definition", type text},
            {"limitations", type text}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"metric_id", "Metric ID"},
            {"name", "Metric"},
            {"status", "Availability"},
            {"definition", "Definition"},
            {"limitations", "Limitations"}
        }
    )
in
    Renamed
