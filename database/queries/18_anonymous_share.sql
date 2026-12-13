-- question: What proportion of donations is anonymous?
-- logic: The same conditional aggregation runs for each gift band and, through GROUPING SETS, for all gifts.
-- finding: 18.6% of gifts and 19.6% of the money are anonymous. The share is highest at both ends: 22.1% under EUR 20 and 22.6% from EUR 500.
-- limits: Anonymous gifts are in every funding total but can never be tied to a person.

SELECT
    COALESCE(gift_band, 'ALL GIFTS') AS gift_band,
    COUNT(*) AS gifts,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_anonymous) / COUNT(*), 1) AS anonymous_gifts_pct,
    ROUND(100 * SUM(amount_eur) FILTER (WHERE is_anonymous) / SUM(amount_eur), 1) AS anonymous_money_pct
FROM analytics.v_donations
WHERE donation_type = 'individual'
GROUP BY GROUPING SETS ((gift_band_key, gift_band), ())
ORDER BY gift_band_key NULLS LAST;
