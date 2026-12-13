-- question: Which campaign categories are associated with higher funding?
-- logic: The median is the main measure because single campaigns distort the mean. RANK orders categories by it, and small categories are marked.
-- finding: Independent journalism has the highest median (EUR 12,478), three times Education (EUR 3,950).
-- limits: Journalism has 18 campaigns, so treat the gap as indicative. Goals also differ between categories.

SELECT
    RANK() OVER (ORDER BY PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY collected_amount) DESC)
        AS position,
    category,
    COUNT(*) AS campaigns,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY collected_amount)::numeric, 0) AS median_collected,
    ROUND(AVG(collected_amount), 0) AS mean_collected,
    ROUND(100.0 * AVG(is_successful::int), 1) AS success_rate_pct,
    COUNT(*) < 20 AS small_sample
FROM analytics.v_campaigns
GROUP BY category
ORDER BY position;
