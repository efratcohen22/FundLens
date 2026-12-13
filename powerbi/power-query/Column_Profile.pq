let
    Source = LoadTable("column_profile"),
    Selected = Table.SelectColumns(Source, {"source_table", "column_name", "row_count", "missing_count", "distinct_count", "completeness"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"source_table", type text},
            {"column_name", type text},
            {"row_count", Int64.Type},
            {"missing_count", Int64.Type},
            {"distinct_count", Int64.Type},
            {"completeness", type number}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"source_table", "Source Table"},
            {"column_name", "Column"},
            {"row_count", "Rows"},
            {"missing_count", "Missing"},
            {"distinct_count", "Distinct"},
            {"completeness", "Completeness"}
        }
    )
in
    Renamed
