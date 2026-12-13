let
    Source = LoadTable("reconciliation"),
    Selected = Table.SelectColumns(Source, {"check_name", "expected", "actual", "difference", "passed", "note"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"check_name", type text},
            {"expected", Currency.Type},
            {"actual", Currency.Type},
            {"difference", Currency.Type},
            {"passed", type logical},
            {"note", type text}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"check_name", "Check"},
            {"expected", "Expected"},
            {"actual", "Actual"},
            {"difference", "Difference"},
            {"passed", "Passed"},
            {"note", "Note"}
        }
    )
in
    Renamed
