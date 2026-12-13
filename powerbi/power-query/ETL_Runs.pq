let
    Source = LoadTable("etl_runs"),
    Selected = Table.SelectColumns(Source, {"run_id", "started_at", "finished_at", "status", "rows_extracted", "rows_loaded", "rows_quarantined", "duration_seconds"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"run_id", Int64.Type},
            {"started_at", type datetime},
            {"finished_at", type datetime},
            {"status", type text},
            {"rows_extracted", Int64.Type},
            {"rows_loaded", Int64.Type},
            {"rows_quarantined", Int64.Type},
            {"duration_seconds", type number}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"run_id", "Run"},
            {"started_at", "Started"},
            {"finished_at", "Finished"},
            {"status", "Run Status"},
            {"rows_extracted", "Rows Extracted"},
            {"rows_loaded", "Rows Loaded"},
            {"rows_quarantined", "Rows Quarantined"},
            {"duration_seconds", "Seconds"}
        }
    )
in
    Renamed
