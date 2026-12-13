-- question: What actionable recommendations are supported by the data?
-- logic: Early momentum is tested without using the outcome: only pledges from the first seven days count. Campaigns are grouped by how much of the goal they raised in that week, and success is compared.
-- finding: The first week is the best early signal: campaigns under 10% of their goal after seven days succeeded 53.8% of the time, and those above 30% almost always did (201 of 202).
-- limits: First-week money counts towards the goal, and strong projects start strong, so this is an early-warning indicator and not a causal effect.

WITH first_week AS (
    SELECT c.campaign_key, c.is_successful,
           COALESCE(SUM(d.amount_eur), 0) / MAX(c.min_goal) AS first_week_share
    FROM analytics.v_campaigns c
    LEFT JOIN analytics.v_donations d
           ON d.campaign_key = c.campaign_key
          AND d.donation_date < c.published_date + 7
    GROUP BY c.campaign_key, c.is_successful
)
SELECT
    CASE WHEN first_week_share < 0.10 THEN '1 under 10% of goal'
         WHEN first_week_share < 0.20 THEN '2 10-19%'
         WHEN first_week_share < 0.30 THEN '3 20-29%'
         WHEN first_week_share < 0.50 THEN '4 30-49%'
         ELSE '5 50% and over' END AS pledged_in_first_week,
    COUNT(*) AS campaigns,
    COUNT(*) FILTER (WHERE is_successful) AS funded,
    ROUND(100.0 * AVG(is_successful::int), 1) AS success_rate_pct
FROM first_week
GROUP BY 1
ORDER BY 1;
