-- question: Which donor segments contribute the largest share of funding?
-- logic: Segments are gift-size bands from business_rules.yaml, because people cannot be segmented. Windows over aggregates give each band's share of gifts and of money.
-- finding: Gifts of EUR 100 and more are 13.9% of gifts and 56.2% of the money. Gifts under EUR 20 are 28.3% of gifts and 5.3% of the money.
-- limits: Bands are a configurable choice and describe gifts, not people.

SELECT
    gift_band,
    COUNT(*) AS gifts,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_of_gifts_pct,
    SUM(amount_eur) AS amount,
    ROUND(100 * SUM(amount_eur) / SUM(SUM(amount_eur)) OVER (), 1) AS share_of_money_pct
FROM analytics.v_donations
WHERE is_collected AND donation_type = 'individual'
GROUP BY gift_band_key, gift_band
ORDER BY gift_band_key;
