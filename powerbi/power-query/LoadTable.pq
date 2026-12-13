(viewName as text) as table =>
let
    // Both modes expose the same columns, so every table query below is identical.
    FromWarehouse = () =>
        PostgreSQL.Database(ServerName, DatabaseName, [CommandTimeout = #duration(0, 0, 2, 0)])
            {[Schema = "bi", Item = viewName]}[Data],
    FromCsv = () =>
        let
            Source = Csv.Document(
                File.Contents(SampleFolder & viewName & ".csv"),
                [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
            ),
            Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
            BlankToNull = Table.ReplaceValue(
                Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)
            )
        in
            BlankToNull,
    Result = if DataMode = "PostgreSQL" then FromWarehouse() else FromCsv()
in
    Result
