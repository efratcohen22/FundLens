-- Analytical views. These are the only objects the API and the assistant can read.
-- They expose no donor codes, no support messages and no source row numbers.

CREATE VIEW analytics.v_donations AS
SELECT
    dd.full_date            AS donation_date,
    dd.month_start          AS donation_month,
    dd.year                 AS donation_year,
    dd.quarter              AS donation_quarter,
    dd.weekday_name         AS donation_weekday,
    dd.is_stable_window,
    f.amount_eur,
    f.donation_type,
    s.status_name           AS donation_status,
    s.is_collected,
    f.is_anonymous,
    f.received_match,
    f.reward_declined,
    f.is_outlier,
    b.gift_band_key,
    b.gift_band,
    c.campaign_key,
    c.campaign_name,
    ft.funding_type,
    cat.category_name       AS category,
    c.legal_type,
    c.language,
    c.is_successful
FROM warehouse.fact_donations f
JOIN warehouse.dim_date dd            USING (date_key)
JOIN warehouse.dim_donation_status s  USING (status_key)
JOIN warehouse.dim_gift_band b        USING (gift_band_key)
JOIN warehouse.dim_campaign c         USING (campaign_key)
JOIN warehouse.dim_funding_type ft    USING (funding_type_key)
JOIN warehouse.dim_category cat       USING (category_key);
COMMENT ON VIEW analytics.v_donations IS
    'One row per donation transaction. donation_type separates individual gifts from institutional matches.';

-- Donations are aggregated to campaign grain BEFORE the join, so campaign
-- measures (goal, backers) can never be multiplied by the number of donations.
CREATE VIEW analytics.v_campaigns AS
WITH gifts AS (
    SELECT
        f.campaign_key,
        SUM(f.amount_eur)                                                        AS pledged_amount,
        SUM(f.amount_eur) FILTER (WHERE s.is_collected)                          AS collected_amount,
        SUM(f.amount_eur) FILTER (WHERE s.is_collected AND f.donation_type = 'individual')
                                                                                 AS individual_collected,
        SUM(f.amount_eur) FILTER (WHERE s.is_collected AND f.donation_type = 'institutional_match')
                                                                                 AS matched_collected,
        COUNT(*) FILTER (WHERE f.donation_type = 'individual')                   AS individual_gifts
    FROM warehouse.fact_donations f
    JOIN warehouse.dim_donation_status s USING (status_key)
    GROUP BY f.campaign_key
)
SELECT
    c.campaign_key,
    c.campaign_name,
    c.url,
    ft.funding_type,
    cat.category_name                                AS category,
    c.matchfunding_call,
    c.legal_type,
    c.language,
    c.location,
    c.published_date,
    date_trunc('month', c.published_date)::date      AS published_month,
    date_trunc('quarter', c.published_date)::date    AS published_quarter,
    c.finished_date,
    c.duration_days,
    c.is_successful,
    c.min_goal,
    c.max_goal,
    COALESCE(g.pledged_amount, 0)                    AS pledged_amount,
    COALESCE(g.collected_amount, 0)                  AS collected_amount,
    COALESCE(g.individual_collected, 0)              AS individual_collected,
    COALESCE(g.matched_collected, 0)                 AS matched_collected,
    COALESCE(g.individual_gifts, 0)                  AS individual_gifts,
    ROUND(COALESCE(g.pledged_amount, 0) / c.min_goal, 4) AS goal_achievement,
    GREATEST(c.min_goal - COALESCE(g.pledged_amount, 0), 0) AS funding_gap,
    p.backers,
    p.new_backers,
    p.returning_backers,
    p.days_to_goal
FROM warehouse.dim_campaign c
JOIN warehouse.fact_campaign_performance p USING (campaign_key)
JOIN warehouse.dim_funding_type ft         USING (funding_type_key)
JOIN warehouse.dim_category cat            USING (category_key)
LEFT JOIN gifts g                          USING (campaign_key);
COMMENT ON VIEW analytics.v_campaigns IS
    'One row per campaign. Backers are unique within a campaign, not across campaigns.';

CREATE VIEW analytics.v_campaign_sdg AS
SELECT v.*, s.sdg_key, s.sdg_name AS sdg, b.allocation_weight
FROM analytics.v_campaigns v
JOIN warehouse.bridge_campaign_sdg b USING (campaign_key)
JOIN warehouse.dim_sdg s             USING (sdg_key);
COMMENT ON VIEW analytics.v_campaign_sdg IS
    'One row per campaign and SDG. Multiply amounts by allocation_weight before summing across SDGs.';

CREATE VIEW analytics.v_monthly_funding AS
WITH months AS (
    SELECT DISTINCT month_start, is_stable_window
    FROM warehouse.dim_date
    WHERE full_date BETWEEN '2017-02-01' AND '2019-06-30'
),
gifts AS (
    SELECT
        d.month_start,
        SUM(f.amount_eur)                                                                 AS pledged_amount,
        SUM(f.amount_eur) FILTER (WHERE s.is_collected)                                   AS collected_amount,
        SUM(f.amount_eur) FILTER (WHERE s.is_collected AND f.donation_type = 'individual')
                                                                                          AS individual_collected,
        SUM(f.amount_eur) FILTER (WHERE s.is_collected AND f.donation_type = 'institutional_match')
                                                                                          AS matched_collected,
        COUNT(*) FILTER (WHERE f.donation_type = 'individual')                            AS individual_gifts
    FROM warehouse.fact_donations f
    JOIN warehouse.dim_date d            USING (date_key)
    JOIN warehouse.dim_donation_status s USING (status_key)
    GROUP BY d.month_start
),
launches AS (
    SELECT date_trunc('month', published_date)::date AS month_start, COUNT(*) AS campaigns_launched
    FROM warehouse.dim_campaign GROUP BY 1
)
SELECT
    m.month_start                            AS month,
    m.is_stable_window,
    COALESCE(g.pledged_amount, 0)            AS pledged_amount,
    COALESCE(g.collected_amount, 0)          AS collected_amount,
    COALESCE(g.individual_collected, 0)      AS individual_collected,
    COALESCE(g.matched_collected, 0)         AS matched_collected,
    COALESCE(g.individual_gifts, 0)          AS individual_gifts,
    COALESCE(l.campaigns_launched, 0)        AS campaigns_launched
FROM months m
LEFT JOIN gifts g    USING (month_start)
LEFT JOIN launches l USING (month_start);
COMMENT ON VIEW analytics.v_monthly_funding IS
    'One row per calendar month. Compare months only where is_stable_window is true.';

-- Campaign cohort analysis: how quickly each launch quarter raised its money.
CREATE VIEW analytics.v_launch_cohort_funding AS
WITH weekly AS (
    SELECT
        date_trunc('quarter', c.published_date)::date                    AS launch_quarter,
        GREATEST((d.full_date - c.published_date) / 7, 0)                AS week_since_launch,
        SUM(f.amount_eur)                                                AS pledged_amount
    FROM warehouse.fact_donations f
    JOIN warehouse.dim_campaign c USING (campaign_key)
    JOIN warehouse.dim_date d     USING (date_key)
    GROUP BY 1, 2
),
totals AS (
    SELECT launch_quarter, SUM(pledged_amount) AS total_pledged FROM weekly GROUP BY 1
),
grid AS (
    SELECT s.launch_quarter, s.campaigns, w AS week_since_launch
    FROM (
        SELECT date_trunc('quarter', published_date)::date AS launch_quarter, COUNT(*) AS campaigns
        FROM warehouse.dim_campaign GROUP BY 1
    ) s
    CROSS JOIN generate_series(0, 12) AS w
),
running AS (
    SELECT
        g.launch_quarter,
        g.campaigns,
        g.week_since_launch,
        SUM(COALESCE(w.pledged_amount, 0)) OVER (
            PARTITION BY g.launch_quarter ORDER BY g.week_since_launch
        ) AS cumulative_pledged
    FROM grid g
    LEFT JOIN weekly w USING (launch_quarter, week_since_launch)
)
SELECT r.launch_quarter, r.campaigns, r.week_since_launch, r.cumulative_pledged,
       ROUND(r.cumulative_pledged / NULLIF(t.total_pledged, 0), 4) AS cumulative_share
FROM running r
JOIN totals t USING (launch_quarter);
COMMENT ON VIEW analytics.v_launch_cohort_funding IS
    'Share of the final pledged amount raised by each launch quarter, by full weeks since launch.';

-- Monitoring views always describe the latest successful load.
CREATE VIEW analytics.v_etl_runs AS
SELECT run_id, started_at, finished_at, status, rows_extracted, rows_loaded, rows_quarantined,
       ROUND(EXTRACT(EPOCH FROM finished_at - started_at)::numeric, 2) AS duration_seconds
FROM ops.etl_runs;

CREATE VIEW analytics.v_data_quality_issues AS
SELECT rule_code, severity, entity, description, action, record_count, amount_eur
FROM ops.data_quality_issues
WHERE run_id = (SELECT MAX(run_id) FROM ops.data_quality_issues);

CREATE VIEW analytics.v_column_profile AS
SELECT source_table, column_name, row_count, missing_count, distinct_count,
       ROUND(1 - missing_count::numeric / NULLIF(row_count, 0), 4) AS completeness
FROM ops.column_profile
WHERE run_id = (SELECT MAX(run_id) FROM ops.column_profile);

CREATE VIEW analytics.v_reconciliation AS
SELECT check_name, expected, actual, difference, passed, note
FROM ops.reconciliation
WHERE run_id = (SELECT MAX(run_id) FROM ops.reconciliation);

CREATE VIEW analytics.v_metric_definitions AS
SELECT metric_id, name, status, definition FROM ops.metric_definitions;
