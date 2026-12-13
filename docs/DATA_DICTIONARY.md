# Data Dictionary

Generated from [database/models](../database/models/__init__.py) and the live database by `python scripts/build_reference_docs.py`.

| Schema | Contents | Who can read it |
|---|---|---|
| `warehouse` | Star schema: facts, dimensions, one bridge | Owner only |
| `ops` | Load history, quality issues, reconciliation, metric definitions | Owner only |
| `analytics` | Views for the API and the assistant | `fundlens_reader`, SELECT only |
| `bi` | Views for Power BI | `fundlens_bi`, SELECT only |

The source donor code is not stored in any schema, because it does not identify people (see [LIMITATIONS.md](LIMITATIONS.md)). Neither is the text of support messages.

## Star schema

```mermaid
erDiagram
    dim_funding_type ||--o{ dim_campaign : funding_type_key
    dim_category ||--o{ dim_campaign : category_key
    dim_sdg ||--o{ bridge_campaign_sdg : sdg_key
    dim_campaign ||--o{ bridge_campaign_sdg : campaign_key
    dim_campaign ||--o| fact_campaign_performance : campaign_key
    dim_date ||--o{ fact_campaign_performance : published_date_key
    dim_campaign ||--o{ fact_donations : campaign_key
    dim_donation_status ||--o{ fact_donations : status_key
    dim_gift_band ||--o{ fact_donations : gift_band_key
    dim_date ||--o{ fact_donations : date_key
    dim_category {
        integer category_key PK
        varchar category_name
        varchar source_title
    }
    dim_date {
        integer date_key PK
        date full_date
        smallint year
        smallint quarter
        smallint month
        varchar month_name
        date month_start
        varchar year_month
        smallint iso_weekday
        varchar weekday_name
        boolean is_stable_window
    }
    dim_donation_status {
        integer status_key PK
        varchar status_code
        varchar status_name
        boolean is_collected
    }
    dim_funding_type {
        integer funding_type_key PK
        varchar source_code
        varchar funding_type
    }
    dim_gift_band {
        integer gift_band_key PK
        varchar gift_band
        numeric min_amount
    }
    dim_sdg {
        integer sdg_key PK
        varchar sdg_name
        text full_title
        text url
    }
    dim_campaign {
        integer campaign_key PK
        text project_id
        text campaign_name
        text url
        integer funding_type_key FK
        integer category_key FK
        varchar matchfunding_call
        varchar language
        varchar legal_type
        text location
        date published_date
        date finished_date
        date goal_reached_date
        integer duration_days
        boolean is_successful
        numeric min_goal
        numeric max_goal
    }
    bridge_campaign_sdg {
        integer campaign_key PK
        integer sdg_key PK
        numeric allocation_weight
    }
    fact_campaign_performance {
        integer campaign_key PK
        integer published_date_key FK
        numeric published_amount
        numeric published_matched
        numeric published_returned
        numeric published_reinvested
        numeric published_pct_reached
        integer backers
        integer new_backers
        integer returning_backers
        integer days_to_goal
        integer rewards_offered
    }
    fact_donations {
        integer donation_key PK
        integer campaign_key FK
        integer date_key FK
        integer status_key FK
        integer gift_band_key FK
        datetime donated_at
        numeric amount_eur
        varchar donation_type
        boolean is_anonymous
        boolean received_match
        boolean reward_declined
        boolean has_message
        boolean is_duplicate_candidate
        boolean is_outlier
        integer run_id FK
    }
```

## ops.etl_runs

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| run_id | integer |  | PK |  |
| started_at | datetime |  |  |  |
| finished_at | datetime | yes |  |  |
| status | varchar(20) |  |  |  |
| source_fingerprint | varchar(64) |  |  | Hash of the raw files and rules. An unchanged hash skips the load |
| rows_extracted | integer | yes |  |  |
| rows_loaded | integer | yes |  |  |
| rows_quarantined | integer | yes |  |  |
| error | text | yes |  |  |

## ops.metric_definitions

Copy of semantic/metrics/metrics.yaml, so BI tools can show definitions.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| metric_id | varchar(60) |  | PK |  |
| name | varchar(80) |  |  |  |
| status | varchar(15) |  |  |  |
| definition | json |  |  |  |

## warehouse.dim_category

Goteo "social commitment" chosen by the campaign owner.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| category_key | integer |  | PK |  |
| category_name | varchar(60) |  |  |  |
| source_title | varchar(60) |  |  | Goteo's own title for the category |

## warehouse.dim_date

Grain: one calendar day.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| date_key | integer |  | PK | yyyymmdd |
| full_date | date |  |  |  |
| year | smallint |  |  |  |
| quarter | smallint |  |  |  |
| month | smallint |  |  |  |
| month_name | varchar(9) |  |  |  |
| month_start | date |  |  | First day of the month |
| year_month | varchar(7) |  |  |  |
| iso_weekday | smallint |  |  |  |
| weekday_name | varchar(9) |  |  |  |
| is_stable_window | boolean |  |  | May 2017 to February 2019, when campaign coverage is complete |

## warehouse.dim_donation_status

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| status_key | integer |  | PK |  |
| status_code | varchar(30) |  |  |  |
| status_name | varchar(40) |  |  |  |
| is_collected | boolean |  |  | False when the money went back to the donor |

## warehouse.dim_funding_type

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| funding_type_key | integer |  | PK |  |
| source_code | varchar(60) |  |  | Funding type exactly as written in the source |
| funding_type | varchar(60) |  |  |  |

## warehouse.dim_gift_band

Configurable gift-size segments (config/business_rules.yaml).

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| gift_band_key | integer |  | PK | Order of the bands, smallest first |
| gift_band | varchar(40) |  |  |  |
| min_amount | numeric(14, 2) |  |  | Inclusive lower bound of the band, EUR |

## warehouse.dim_sdg

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| sdg_key | integer |  | PK |  |
| sdg_name | varchar(80) |  |  |  |
| full_title | text |  |  | Official UN wording |
| url | text |  |  |  |

## ops.column_profile

Completeness of every source column.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| run_id | integer |  | PK → etl_runs |  |
| source_table | varchar(20) |  | PK |  |
| column_name | varchar(40) |  | PK |  |
| row_count | integer |  |  |  |
| missing_count | integer |  |  |  |
| distinct_count | integer |  |  |  |

## ops.data_quality_issues

Grain: one rule per run.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| issue_id | integer |  | PK |  |
| run_id | integer |  | → etl_runs |  |
| rule_code | varchar(40) |  |  |  |
| severity | varchar(10) |  |  |  |
| entity | varchar(20) |  |  |  |
| description | text |  |  |  |
| action | text |  |  |  |
| record_count | integer |  |  |  |
| amount_eur | numeric(14, 2) | yes |  | EUR, always above zero |
| samples | json |  |  | Up to five affected campaigns |

## ops.reconciliation

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| run_id | integer |  | PK → etl_runs |  |
| check_name | varchar(80) |  | PK |  |
| expected | numeric(14, 2) |  |  |  |
| actual | numeric(14, 2) |  |  |  |
| difference | numeric(14, 2) |  |  |  |
| passed | boolean |  |  |  |
| note | text |  |  |  |

## warehouse.dim_campaign

Grain: one campaign. Descriptive attributes only; results live in the fact.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| campaign_key | integer |  | PK |  |
| project_id | text |  |  | Goteo's campaign identifier |
| campaign_name | text |  |  |  |
| url | text |  |  |  |
| funding_type_key | integer |  | → dim_funding_type |  |
| category_key | integer |  | → dim_category |  |
| matchfunding_call | varchar(60) | yes |  | Name of the match-funding call, if any |
| language | varchar(20) |  |  |  |
| legal_type | varchar(30) |  |  | Legal form of the organizer, 'Not stated' when blank |
| location | text | yes |  | As typed by the organizer, not standardized |
| published_date | date |  |  | Launch day |
| finished_date | date |  |  | Day the campaign closed |
| goal_reached_date | date | yes |  | Blank when the goal was not reached |
| duration_days | integer |  |  | Result of Goteo's rules, not a choice made by the organizer |
| is_successful | boolean |  |  | Goteo's own status 'funded' |
| min_goal | numeric(14, 2) |  |  | Minimum goal, EUR. Decides success |
| max_goal | numeric(14, 2) |  |  | Optimum goal, EUR |

## warehouse.bridge_campaign_sdg

Grain: campaign x SDG. Weights add up to 1 per campaign, so weighted sums never inflate.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| campaign_key | integer |  | PK → dim_campaign |  |
| sdg_key | integer |  | PK → dim_sdg |  |
| allocation_weight | numeric(9, 8) |  |  | 1 divided by the campaign's number of SDGs |

## warehouse.fact_campaign_performance

Grain: one campaign. Results published by Goteo, used as control totals too.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| campaign_key | integer |  | PK → dim_campaign |  |
| published_date_key | integer |  | → dim_date |  |
| published_amount | numeric(14, 2) |  |  | Total published by Goteo, used as a control total |
| published_matched | numeric(14, 2) | yes |  | Matching published by Goteo |
| published_returned | numeric(14, 2) | yes |  | Returns published by Goteo |
| published_reinvested | numeric(14, 2) | yes |  | Returns kept in the donor's Goteo wallet |
| published_pct_reached | numeric(12, 4) |  |  | Percent of the minimum goal, as published |
| backers | integer |  |  | Unique people within this campaign. Must not be read as unique across campaigns |
| new_backers | integer | yes |  | First-time Goteo members. Blank when Goteo did not publish the split |
| returning_backers | integer | yes |  | Members who were on Goteo before. Blank when not published |
| days_to_goal | integer | yes |  | Days from launch to the minimum goal |
| rewards_offered | integer | yes |  |  |

## warehouse.fact_donations

Grain: one transaction row of the source file (gift or institutional match).

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| donation_key | integer |  | PK | Line number in the source CSV |
| campaign_key | integer |  | → dim_campaign |  |
| date_key | integer |  | → dim_date | yyyymmdd |
| status_key | integer |  | → dim_donation_status |  |
| gift_band_key | integer |  | → dim_gift_band | Order of the bands, smallest first |
| donated_at | datetime |  |  |  |
| amount_eur | numeric(14, 2) |  |  | EUR, always above zero |
| donation_type | varchar(20) |  |  | individual or institutional_match |
| is_anonymous | boolean |  |  | Source donor code 0 |
| received_match | boolean |  |  | An institution matched this gift |
| reward_declined | boolean |  |  | The donor gave up the reward |
| has_message | boolean |  |  | A support message exists. Its text is not stored |
| is_duplicate_candidate | boolean |  |  | Same campaign, amount, donor code, second and type as another row. Kept |
| is_outlier | boolean |  |  | Above the Tukey fence on log amounts. Kept |
| run_id | integer |  | → etl_runs |  |

## Views

| View | Columns |
|---|---|
| `analytics.v_campaign_sdg` | campaign_key, campaign_name, url, funding_type, category, matchfunding_call, legal_type, language, location, published_date, published_month, published_quarter, finished_date, duration_days, is_successful, min_goal, max_goal, pledged_amount, collected_amount, individual_collected, matched_collected, individual_gifts, goal_achievement, funding_gap, backers, new_backers, returning_backers, days_to_goal, sdg_key, sdg, allocation_weight |
| `analytics.v_campaigns` | campaign_key, campaign_name, url, funding_type, category, matchfunding_call, legal_type, language, location, published_date, published_month, published_quarter, finished_date, duration_days, is_successful, min_goal, max_goal, pledged_amount, collected_amount, individual_collected, matched_collected, individual_gifts, goal_achievement, funding_gap, backers, new_backers, returning_backers, days_to_goal |
| `analytics.v_column_profile` | source_table, column_name, row_count, missing_count, distinct_count, completeness |
| `analytics.v_data_quality_issues` | rule_code, severity, entity, description, action, record_count, amount_eur |
| `analytics.v_donations` | donation_date, donation_month, donation_year, donation_quarter, donation_weekday, is_stable_window, amount_eur, donation_type, donation_status, is_collected, is_anonymous, received_match, reward_declined, is_outlier, gift_band_key, gift_band, campaign_key, campaign_name, funding_type, category, legal_type, language, is_successful |
| `analytics.v_etl_runs` | run_id, started_at, finished_at, status, rows_extracted, rows_loaded, rows_quarantined, duration_seconds |
| `analytics.v_launch_cohort_funding` | launch_quarter, campaigns, week_since_launch, cumulative_pledged, cumulative_share |
| `analytics.v_metric_definitions` | metric_id, name, status, definition |
| `analytics.v_monthly_funding` | month, is_stable_window, pledged_amount, collected_amount, individual_collected, matched_collected, individual_gifts, campaigns_launched |
| `analytics.v_reconciliation` | check_name, expected, actual, difference, passed, note |
| `bi.bridge_campaign_sdg` | campaign_key, sdg_key, allocation_weight |
| `bi.column_profile` | source_table, column_name, row_count, missing_count, distinct_count, completeness |
| `bi.data_quality_issues` | rule_code, severity, entity, description, action, record_count, amount_eur |
| `bi.dim_campaign` | campaign_key, campaign_name, url, funding_type, category_name, legal_type, language, published_date, finished_date, duration_days, is_successful |
| `bi.dim_date` | date_key, full_date, year, quarter, month, month_name, month_start, year_month, iso_weekday, weekday_name, is_stable_window |
| `bi.dim_donation_status` | status_key, status_name, is_collected |
| `bi.dim_gift_band` | gift_band_key, gift_band, min_amount |
| `bi.dim_sdg` | sdg_key, sdg_name |
| `bi.etl_runs` | run_id, started_at, finished_at, status, rows_extracted, rows_loaded, rows_quarantined, duration_seconds |
| `bi.fact_campaign_performance` | campaign_key, published_date_key, min_goal, pledged_amount, individual_gifts, backers, new_backers, returning_backers, days_to_goal |
| `bi.fact_donations` | campaign_key, date_key, status_key, gift_band_key, amount_eur, donation_type, is_anonymous, received_match |
| `bi.launch_cohort_funding` | launch_quarter, campaigns, week_since_launch, cumulative_pledged, cumulative_share |
| `bi.metric_catalog` | metric_id, name, status, definition, limitations |
| `bi.reconciliation` | check_name, expected, actual, difference, passed, note |
