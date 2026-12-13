# Power BI Setup

## Open it

1. Install Power BI Desktop. The project was built and tested with version 2.160.
2. Set the folder of the sample data: it is stored as an absolute path, so it must match your computer. Either run
   `python -m powerbi.build_project`, which writes your own path, or use **Transform data > Edit parameters** and set
   `SampleFolder` to `...\powerbi\sample-data\`, ending with a backslash.
3. Open `powerbi/FundLens.pbip`.
4. Choose **Refresh now** in the yellow or grey bar. A project file holds no data, so every visual is blank until then.

There is no PBIX file here. To make one, use **File > Save as** in Desktop.

## Live database instead of CSV

1. Start PostgreSQL and run the pipeline.
2. In **Edit parameters** set `DataMode` to `PostgreSQL`. Check `ServerName` (`127.0.0.1:5544`) and `DatabaseName`.
3. When Desktop asks, choose **Database** and enter the user `fundlens_bi` with the password `BI_DB_PASSWORD` from `.env`.
   This role can only read the `bi` views. Desktop stores the password on your computer, never in the project.

This mode has not been tested in Desktop, because it needs you to enter the password. Both modes share the same
columns, types and steps. For scheduled refresh in the Power BI service, install an on-premises data gateway.

## Pages

| Page | Question | Notable features |
|---|---|---|
| Executive Overview | How is fundraising doing? | Dynamic summary, month trend, campaign tooltip page |
| Donor Intelligence | Who gives, and how much? | Gift bands, launch cohorts, unsupported metrics shown as N/A |
| Campaign Performance | Which campaigns work? | Ranking with data bars, funding types, SDGs |
| Data Quality Monitor | Can I trust this? | Issues, reconciliation, load history |
| Campaign Detail (hidden) | What happened in this campaign? | Right-click a campaign, then **Drill through** |

All pages have the same filters, a **Reset filters** button and a page navigator. Colors and fonts come from
`powerbi/themes/FundLensTheme.json`.

## Model

A star schema: `Donations` and `Campaign Results` are facts, and `Date`, `Campaign`, `Donation Status`, `Gift Band` and
`SDG` are dimensions. `Campaign SDG` is the bridge. All relationships go one way, from dimension to fact.

- Measures: [`powerbi/dax/measures.dax`](../powerbi/dax/measures.dax). Business measures come from the metric catalog.
- Power Query: [`powerbi/power-query/`](../powerbi/power-query). One shared function, `LoadTable`, chooses the source.

## Change it

Edit the generators, not the generated files, then close Desktop and rebuild.

| To change | Edit |
|---|---|
| A metric | `semantic/metrics/metrics.yaml` |
| A table, column or relationship | `powerbi/model_spec.py` and `database/views/02_bi.sql` |
| A page or visual | `powerbi/build_report.py` |

```powershell
python -m powerbi.build_project
python -m powerbi.validate_project          # file schemas and model load
python -m powerbi.validate_project --live   # DAX against SQL, with the project open and refreshed
```

The live check compares 21 metrics in three filter settings and 29 months. The last run found no difference.
Results: [`powerbi/validation_report.json`](../powerbi/validation_report.json).

## UJA case study

`case-studies/uja/powerbi/UJA-Case-Study.pbip` is a separate project in US dollars with embedded data.
Open it, choose **Refresh now**, and it works without any settings.
