let
    Source = LoadTable("bridge_campaign_sdg"),
    Selected = Table.SelectColumns(Source, {"campaign_key", "sdg_key", "allocation_weight"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"campaign_key", Int64.Type},
            {"sdg_key", Int64.Type},
            {"allocation_weight", type number}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"campaign_key", "Campaign Key"},
            {"sdg_key", "SDG Number"},
            {"allocation_weight", "Allocation Weight"}
        }
    )
in
    Renamed
