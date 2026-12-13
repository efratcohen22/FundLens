-- question: How concentrated is fundraising revenue among repeat donors?
-- logic: Concentration per donor is N/A, so it is measured across gifts. NTILE(10) splits gifts into ten equal groups, and a running total gives the cumulative share.
-- finding: The largest 10% of gifts (EUR 100 and more) bring 48.9% of individual contributions. The smallest half brings 14.0%.
-- limits: Concentration of gifts, not of donors. One person may have given several gifts.

WITH ranked AS (
    SELECT amount_eur, NTILE(10) OVER (ORDER BY amount_eur DESC) AS decile
    FROM analytics.v_donations
    WHERE is_collected AND donation_type = 'individual'
)
SELECT
    decile,
    COUNT(*) AS gifts,
    MIN(amount_eur) AS smallest_gift,
    SUM(amount_eur) AS amount,
    ROUND(100 * SUM(amount_eur) / SUM(SUM(amount_eur)) OVER (), 1) AS share_pct,
    ROUND(100 * SUM(SUM(amount_eur)) OVER (ORDER BY decile)
              / SUM(SUM(amount_eur)) OVER (), 1) AS cumulative_share_pct
FROM ranked
GROUP BY decile
ORDER BY decile;
