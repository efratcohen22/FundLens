-- question: What proportion of funding comes from institutional matching?
-- logic: ROLLUP adds a total row. The call itself is the grouping, so each institution's contribution is visible.
-- finding: Matching provided 8.0% of collected funding (EUR 271,703) and 42.2% of the money inside match-funding calls.
-- limits: Lower bound: top-ups by ahoracomparte are not flagged as matches in the source.

SELECT
    COALESCE(matchfunding_call, 'ALL CALLS') AS matchfunding_call,
    COUNT(*) AS campaigns,
    SUM(individual_collected) AS individual_collected,
    SUM(matched_collected) AS matched_collected,
    ROUND(100 * SUM(matched_collected) / NULLIF(SUM(collected_amount), 0), 1) AS share_of_call_pct,
    ROUND(100 * SUM(matched_collected)
          / (SELECT SUM(collected_amount) FROM analytics.v_campaigns), 1) AS share_of_platform_pct
FROM analytics.v_campaigns
WHERE matchfunding_call IS NOT NULL
GROUP BY ROLLUP (matchfunding_call)
ORDER BY GROUPING(matchfunding_call), matched_collected DESC;
