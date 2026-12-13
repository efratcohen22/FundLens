let
    Source = LoadTable("fact_campaign_performance"),
    Selected = Table.SelectColumns(Source, {"campaign_key", "published_date_key", "min_goal", "pledged_amount", "individual_gifts", "backers", "new_backers", "returning_backers", "days_to_goal"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"campaign_key", Int64.Type},
            {"published_date_key", Int64.Type},
            {"min_goal", Currency.Type},
            {"pledged_amount", Currency.Type},
            {"individual_gifts", Int64.Type},
            {"backers", Int64.Type},
            {"new_backers", Int64.Type},
            {"returning_backers", Int64.Type},
            {"days_to_goal", Int64.Type}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"campaign_key", "Campaign Key"},
            {"published_date_key", "Launch Date Key"},
            {"min_goal", "Minimum Goal"},
            {"pledged_amount", "Pledged Amount"},
            {"individual_gifts", "Individual Gifts"},
            {"backers", "Backers"},
            {"new_backers", "New Backers"},
            {"returning_backers", "Returning Backers"},
            {"days_to_goal", "Days to Goal"}
        }
    )
in
    Renamed
