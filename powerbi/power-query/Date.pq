let
    Source = LoadTable("dim_date"),
    Selected = Table.SelectColumns(Source, {"date_key", "full_date", "year", "quarter", "month", "month_name", "month_start", "year_month", "iso_weekday", "weekday_name", "is_stable_window"}, MissingField.Error),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"date_key", Int64.Type},
            {"full_date", type date},
            {"year", Int64.Type},
            {"quarter", Int64.Type},
            {"month", Int64.Type},
            {"month_name", type text},
            {"month_start", type date},
            {"year_month", type text},
            {"iso_weekday", Int64.Type},
            {"weekday_name", type text},
            {"is_stable_window", type logical}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"date_key", "Date Key"},
            {"full_date", "Date"},
            {"year", "Year"},
            {"quarter", "Quarter Number"},
            {"month", "Month Number"},
            {"month_name", "Month Name"},
            {"month_start", "Month"},
            {"year_month", "Year Month"},
            {"iso_weekday", "Weekday Number"},
            {"weekday_name", "Weekday"},
            {"is_stable_window", "Is Stable Window"}
        }
    )
in
    Renamed
