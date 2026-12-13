let
    Source = LoadTable("dim_gift_band"),
    Selected = Table.SelectColumns(Source, {"gift_band_key", "gift_band", "min_amount"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"gift_band_key", Int64.Type},
            {"gift_band", type text},
            {"min_amount", Currency.Type}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"gift_band_key", "Gift Band Key"},
            {"gift_band", "Gift Band"},
            {"min_amount", "Minimum Amount"}
        }
    )
in
    Renamed
