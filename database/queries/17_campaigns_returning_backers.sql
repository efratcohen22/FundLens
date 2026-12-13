-- question: Which campaigns attract returning donors?
-- logic: A minimum of 100 backers removes tiny campaigns with extreme ratios. The subquery adds the platform average for comparison.
-- finding: Civic and human-rights causes rely most on the existing community: in the top ten, 60-77% of backers had a Goteo account, against 30.8% overall.
-- limits: Returning means an earlier Goteo account. The minimum of 100 backers is a judgement call.

SELECT
    campaign_name,
    category,
    backers,
    returning_backers,
    ROUND(100.0 * returning_backers / backers, 1) AS returning_share_pct,
    (SELECT ROUND(100.0 * SUM(returning_backers) / SUM(new_backers + returning_backers), 1)
     FROM analytics.v_campaigns) AS platform_share_pct
FROM analytics.v_campaigns
WHERE new_backers IS NOT NULL AND backers >= 100
ORDER BY returning_share_pct DESC, campaign_name
LIMIT 10;
