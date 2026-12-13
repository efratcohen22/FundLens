let
    Source = LoadTable("dim_campaign"),
    Selected = Table.SelectColumns(Source, {"campaign_key", "campaign_name", "url", "funding_type", "category_name", "legal_type", "language", "published_date", "finished_date", "duration_days", "is_successful"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"campaign_key", Int64.Type},
            {"campaign_name", type text},
            {"url", type text},
            {"funding_type", type text},
            {"category_name", type text},
            {"legal_type", type text},
            {"language", type text},
            {"published_date", type date},
            {"finished_date", type date},
            {"duration_days", Int64.Type},
            {"is_successful", type logical}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"campaign_key", "Campaign Key"},
            {"campaign_name", "Campaign Name"},
            {"url", "Campaign URL"},
            {"funding_type", "Funding Type"},
            {"category_name", "Category"},
            {"legal_type", "Organizer Type"},
            {"language", "Language"},
            {"published_date", "Launch Date"},
            {"finished_date", "End Date"},
            {"duration_days", "Duration Days"},
            {"is_successful", "Is Successful"}
        }
    )
in
    Renamed
