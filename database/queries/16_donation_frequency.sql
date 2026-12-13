-- question: What is the average donation frequency?
-- logic: Gifts divided by unique backers, per campaign. Percentiles show the spread behind the average.
-- finding: Backers give 1.08 gifts per campaign. Nine in ten campaigns stay at or below 1.25.
-- limits: Frequency across campaigns cannot be observed.

SELECT
    ROUND(SUM(individual_gifts)::numeric / SUM(backers), 3) AS gifts_per_backer_overall,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY individual_gifts::numeric / backers)::numeric, 3)
        AS median_campaign,
    ROUND(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY individual_gifts::numeric / backers)::numeric, 3)
        AS p90_campaign,
    COUNT(*) AS campaigns
FROM analytics.v_campaigns
WHERE backers > 0;
