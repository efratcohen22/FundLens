-- Star schema for Power BI. Views keep the report independent of physical tables,
-- and simple SELECTs keep Power Query folding intact.

CREATE VIEW bi.dim_date AS
SELECT date_key, full_date, year, quarter, month, month_name, month_start, year_month,
       iso_weekday, weekday_name, is_stable_window
FROM warehouse.dim_date;

CREATE VIEW bi.dim_campaign AS
SELECT c.campaign_key, c.campaign_name, c.url, ft.funding_type, cat.category_name, c.legal_type,
       c.language, c.published_date, c.finished_date, c.duration_days, c.is_successful
FROM warehouse.dim_campaign c
JOIN warehouse.dim_funding_type ft USING (funding_type_key)
JOIN warehouse.dim_category cat    USING (category_key);

CREATE VIEW bi.dim_donation_status AS
SELECT status_key, status_name, is_collected FROM warehouse.dim_donation_status;

CREATE VIEW bi.dim_gift_band AS
SELECT gift_band_key, gift_band, min_amount FROM warehouse.dim_gift_band;

CREATE VIEW bi.dim_sdg AS
SELECT sdg_key, sdg_name FROM warehouse.dim_sdg;

CREATE VIEW bi.bridge_campaign_sdg AS
SELECT campaign_key, sdg_key, allocation_weight FROM warehouse.bridge_campaign_sdg;

CREATE VIEW bi.fact_donations AS
SELECT campaign_key, date_key, status_key, gift_band_key, amount_eur, donation_type,
       is_anonymous, received_match
FROM warehouse.fact_donations;

CREATE VIEW bi.fact_campaign_performance AS
SELECT campaign_key, TO_CHAR(published_date, 'YYYYMMDD')::int AS published_date_key, min_goal,
       pledged_amount, individual_gifts, backers, new_backers, returning_backers, days_to_goal
FROM analytics.v_campaigns;

CREATE VIEW bi.launch_cohort_funding AS
SELECT TO_CHAR(launch_quarter, 'YYYY "Q"Q') AS launch_quarter, campaigns, week_since_launch,
       cumulative_pledged, cumulative_share
FROM analytics.v_launch_cohort_funding;
CREATE VIEW bi.data_quality_issues   AS SELECT * FROM analytics.v_data_quality_issues;
CREATE VIEW bi.reconciliation        AS SELECT * FROM analytics.v_reconciliation;
CREATE VIEW bi.column_profile        AS SELECT * FROM analytics.v_column_profile;
CREATE VIEW bi.etl_runs              AS SELECT * FROM analytics.v_etl_runs;
CREATE VIEW bi.metric_catalog AS
SELECT metric_id, name, status,
       definition ->> 'definition'  AS definition,
       definition ->> 'limitations' AS limitations
FROM ops.metric_definitions;
