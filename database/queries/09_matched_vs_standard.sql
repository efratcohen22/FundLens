-- question: How do matched and non-matched campaigns differ?
-- logic: One row per funding type with ratios of sums and medians. Individual money per campaign is shown next to the total, so the match itself is not mistaken for extra giving by people.
-- finding: Live match-funding campaigns succeeded more often (91.9% against 82.6%) with higher goals. People gave a median of EUR 4,829 to them, against EUR 3,776 for standard campaigns.
-- limits: Institutions select the projects they match, so this is an association and not the effect of matching. All 22 end-of-campaign matcher projects are successes by design, because the top-up requires reaching the goal.

SELECT
    funding_type,
    COUNT(*) AS campaigns,
    ROUND(100.0 * AVG(is_successful::int), 1) AS success_rate_pct,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY min_goal)::numeric, 0) AS median_goal,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY collected_amount)::numeric, 0) AS median_collected,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY individual_collected)::numeric, 0)
        AS median_individual_collected,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY backers) AS median_backers
FROM analytics.v_campaigns
GROUP BY funding_type
ORDER BY campaigns DESC;
