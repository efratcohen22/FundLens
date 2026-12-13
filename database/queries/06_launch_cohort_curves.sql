-- question: Which donor cohorts demonstrate the strongest retention?
-- logic: Donor cohorts are N/A, so the cohort is the launch quarter of a campaign. Conditional aggregation pivots the view into a cohort table: the share of final pledges raised by week 1, 2, 4, 6, 8 and 12.
-- finding: Cohorts behave alike: 18-35% of the money arrives in the first seven days and 82-93% by week 6, when Goteo's 40-day funding round closes.
-- limits: Q2 2019 has only 4 campaigns. Curves show the share of each cohort's own total, not its size.

SELECT
    launch_quarter,
    MAX(campaigns) AS campaigns,
    ROUND(100 * MAX(cumulative_share) FILTER (WHERE week_since_launch = 0), 0)  AS week_1_pct,
    ROUND(100 * MAX(cumulative_share) FILTER (WHERE week_since_launch = 1), 0)  AS week_2_pct,
    ROUND(100 * MAX(cumulative_share) FILTER (WHERE week_since_launch = 3), 0)  AS week_4_pct,
    ROUND(100 * MAX(cumulative_share) FILTER (WHERE week_since_launch = 5), 0)  AS week_6_pct,
    ROUND(100 * MAX(cumulative_share) FILTER (WHERE week_since_launch = 7), 0)  AS week_8_pct,
    ROUND(100 * MAX(cumulative_share) FILTER (WHERE week_since_launch = 11), 0) AS week_12_pct
FROM analytics.v_launch_cohort_funding
GROUP BY launch_quarter
ORDER BY launch_quarter;
