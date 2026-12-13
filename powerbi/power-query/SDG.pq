let
    Source = LoadTable("dim_sdg"),
    Selected = Table.SelectColumns(Source, {"sdg_key", "sdg_name"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"sdg_key", Int64.Type},
            {"sdg_name", type text}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"sdg_key", "SDG Number"},
            {"sdg_name", "SDG"}
        }
    )
in
    Renamed
