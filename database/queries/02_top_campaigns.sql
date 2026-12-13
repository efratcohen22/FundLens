-- question: Which campaigns generated the most funding?
-- logic: RANK orders campaigns by collected money. A running SUM divided by the grand total gives the cumulative share.
-- finding: The ten largest campaigns raised 16% of all collected money out of 487 campaigns. Three of them are independent journalism.
-- limits: Ranking by money favours campaigns with large goals. Compare it with goal achievement.

SELECT
    RANK() OVER (ORDER BY collected_amount DESC) AS position,
    campaign_name,
    funding_type,
    category,
    collected_amount,
    ROUND(100 * goal_achievement, 0) AS goal_achievement_pct,
    ROUND(100 * SUM(collected_amount) OVER (ORDER BY collected_amount DESC)
              / SUM(collected_amount) OVER (), 1) AS cumulative_share_pct
FROM analytics.v_campaigns
ORDER BY collected_amount DESC
LIMIT 10;
