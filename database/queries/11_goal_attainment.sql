-- question: How frequently do campaigns reach their minimum funding goal?
-- logic: CASE puts campaigns into bands by pledged money over goal. A window over the aggregate gives each band's share.
-- finding: 84.4% of campaigns reached their minimum goal, and 39.6% finished between 100% and 124% of it. Only 31 campaigns ended between 25% and 99%.
-- limits: Two campaigns are marked as funded below their goal, which is why the official success rate is 84.8%.

SELECT
    CASE WHEN goal_achievement < 0.25 THEN '1 under 25%'
         WHEN goal_achievement < 1    THEN '2 25-99%'
         WHEN goal_achievement < 1.25 THEN '3 100-124%'
         WHEN goal_achievement < 2    THEN '4 125-199%'
         ELSE '5 200% and over' END AS pledged_vs_goal,
    COUNT(*) AS campaigns,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct,
    COUNT(*) FILTER (WHERE is_successful) AS marked_funded
FROM analytics.v_campaigns
GROUP BY 1
ORDER BY 1;
