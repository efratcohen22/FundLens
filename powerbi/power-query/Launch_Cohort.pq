let
    Source = LoadTable("launch_cohort_funding"),
    Selected = Table.SelectColumns(Source, {"launch_quarter", "campaigns", "week_since_launch", "cumulative_pledged", "cumulative_share"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"launch_quarter", type text},
            {"campaigns", Int64.Type},
            {"week_since_launch", Int64.Type},
            {"cumulative_pledged", Currency.Type},
            {"cumulative_share", type number}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"launch_quarter", "Launch Quarter"},
            {"campaigns", "Cohort Campaigns"},
            {"week_since_launch", "Week"},
            {"cumulative_pledged", "Cumulative Pledged"},
            {"cumulative_share", "Cumulative Share"}
        }
    )
in
    Renamed
