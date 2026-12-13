# Data Lineage

## Source

| | |
|---|---|
| Dataset | Goteo crowdfunding data, Harvard Dataverse, [doi.org/10.7910/DVN/KTIX3D](https://doi.org/10.7910/DVN/KTIX3D), version 3.0 |
| License | CC0 1.0 for the data. The paper that describes it is CC BY 4.0 |
| Recorded in | [`data/metadata/source_manifest.json`](../data/metadata/source_manifest.json): URLs, sizes, checksums |

The DOI often given for this dataset, `10.6084/m9.figshare.12053847`, leads to a small metadata record on Figshare,
not to the data. The download script reads that record and follows it to Dataverse.

## From file to warehouse

| Source | Becomes | Transformation |
|---|---|---|
| `Goteo_donations_detail_v3.csv` `D_AMOUNT` | `fact_donations.amount_eur` | Number above zero, otherwise quarantined |
| `D_DATETIME` | `donated_at`, `date_key` | Fixed format, otherwise quarantined |
| `D_STATUS` | `status_key` | Collected, Devuelto, Devuelto al monedero become collected, returned, returned to wallet |
| `D_MATCHES` | `donation_type` | Not "NO" means the row is an institution's match. The source mixes SI, YES and names |
| `D_USER` | `is_anonymous` only | Code 0 is anonymous. The code itself is tested and then discarded |
| `D_MATCHED`, `REWARD RESIGN`, `SUPPORT MSG` | Flags | The message text is discarded |
| `PROJECT ID` | `campaign_key` | Rows whose campaign is missing are quarantined: 10,289 rows, €598,440 |
| `Goteo_dataset_coded_v2.csv` | `dim_campaign`, `fact_campaign_performance` | Attributes go to the dimension, published results to the fact |
| `sdg_1` to `sdg_17` | `bridge_campaign_sdg` | One row per flag, with a weight that adds up to 1 per campaign |
| `NEW BACKERS`, `MULTIBACKERS` | `new_backers`, `returning_backers` | One missing half is derived (10 campaigns). If both are missing the split stays blank (76) |
| `Goteo_categories_descriptive.ods` | `dim_category`, `dim_sdg` | English names from `config/business_rules.yaml` |

## From warehouse to screen

```mermaid
flowchart LR
    F[warehouse facts<br/>and dimensions] --> V1[analytics.v_donations]
    F --> V2[analytics.v_campaigns]
    V2 --> V3[analytics.v_campaign_sdg]
    V1 & V2 & V3 --> E[semantic engine] --> API[API and assistant]
    F --> B[bi.* views] --> PBI[Power BI model]
    O[ops tables] --> M[monitoring views] --> API
    M --> PBI
```

Donations are summed per campaign before they meet campaign attributes. Otherwise a campaign with 500 gifts would
count its goal 500 times. `test_joins_do_not_multiply_money` protects this rule.

## Decisions that change numbers

| Question | Decision | Effect |
|---|---|---|
| Is a pledge revenue? | No. Headline funding counts collected money only | €3,395,628, not €3,497,497 |
| Is an institution's match a donation? | Not a person's gift. It counts in funding and is left out of individual figures | €271,703 is shown apart |
| What does "55,419 donations" in the paper mean? | It is the sum of campaign backers. The file has 59,844 individual gifts | The two are never mixed |
| Which months can be compared? | May 2017 to February 2019. Outside it, campaigns are missing | Growth compares ten months with the same ten a year before |
| What about duplicates? | Four look-alike rows are kept and flagged. The total matches the published one with them | No change |
