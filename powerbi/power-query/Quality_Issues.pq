let
    Source = LoadTable("data_quality_issues"),
    Selected = Table.SelectColumns(Source, {"rule_code", "severity", "entity", "description", "action", "record_count", "amount_eur"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"rule_code", type text},
            {"severity", type text},
            {"entity", type text},
            {"description", type text},
            {"action", type text},
            {"record_count", Int64.Type},
            {"amount_eur", Currency.Type}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"rule_code", "Rule"},
            {"severity", "Severity"},
            {"entity", "Entity"},
            {"description", "Finding"},
            {"action", "Action"},
            {"record_count", "Records"},
            {"amount_eur", "Amount Affected"}
        }
    )
in
    Renamed
