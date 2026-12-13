let
    Source = LoadTable("dim_donation_status"),
    Selected = Table.SelectColumns(Source, {"status_key", "status_name", "is_collected"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"status_key", Int64.Type},
            {"status_name", type text},
            {"is_collected", type logical}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"status_key", "Status Key"},
            {"status_name", "Donation Status"},
            {"is_collected", "Is Collected"}
        }
    )
in
    Renamed
