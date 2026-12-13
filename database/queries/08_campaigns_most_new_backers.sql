-- question: Which campaigns attracted the most first-time observed donors?
-- logic: ROW_NUMBER ranks campaigns by new backers. The share column shows whether a campaign is large or unusually good at bringing in new people.
-- finding: Top Manta (1,644) and #PorTodas (1,628) attracted the most new backers. The highest share among the ten is 80.5%, for 'Intentando comprender como funciona el mundo'.
-- limits: New to Goteo, not new to giving. Large campaigns dominate any count.

SELECT
    ROW_NUMBER() OVER (ORDER BY new_backers DESC, campaign_name) AS position,
    campaign_name,
    category,
    new_backers,
    backers,
    ROUND(100.0 * new_backers / NULLIF(backers, 0), 1) AS new_backer_share_pct
FROM analytics.v_campaigns
WHERE new_backers IS NOT NULL
ORDER BY position
LIMIT 10;
