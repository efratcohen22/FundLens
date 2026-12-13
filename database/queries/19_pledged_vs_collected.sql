-- question: How do gross pledged amounts compare with collected amounts?
-- logic: One row per donation status, plus each status as a share of everything pledged.
-- finding: 97.1% of pledged money was collected. EUR 101,869 was returned, 90% of it to bank accounts.
-- limits: Refunds follow Goteo's all-or-nothing rule, so they measure missed goals.

SELECT
    donation_status,
    COUNT(*) AS transactions,
    SUM(amount_eur) AS amount,
    ROUND(100 * SUM(amount_eur) / SUM(SUM(amount_eur)) OVER (), 2) AS share_of_pledged_pct
FROM analytics.v_donations
GROUP BY donation_status
ORDER BY amount DESC;
