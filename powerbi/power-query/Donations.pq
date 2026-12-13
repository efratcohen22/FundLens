let
    Source = LoadTable("fact_donations"),
    Selected = Table.SelectColumns(Source, {"campaign_key", "date_key", "status_key", "gift_band_key", "amount_eur", "donation_type", "is_anonymous", "received_match"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"campaign_key", Int64.Type},
            {"date_key", Int64.Type},
            {"status_key", Int64.Type},
            {"gift_band_key", Int64.Type},
            {"amount_eur", Currency.Type},
            {"donation_type", type text},
            {"is_anonymous", type logical},
            {"received_match", type logical}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"campaign_key", "Campaign Key"},
            {"date_key", "Date Key"},
            {"status_key", "Status Key"},
            {"gift_band_key", "Gift Band Key"},
            {"amount_eur", "Amount"},
            {"donation_type", "Donation Type"},
            {"is_anonymous", "Is Anonymous"},
            {"received_match", "Received Match"}
        }
    )
in
    Renamed
