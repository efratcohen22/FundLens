-- question: Which periods exhibit the strongest fundraising activity?
-- logic: DENSE_RANK orders the stable months by collected money. Launches in the same month are shown because launches drive giving.
-- finding: March 2018 is the strongest month (EUR 321,141), followed by April and May 2018.
-- limits: March 2018 also had 44 launches and #PorTodas, the largest campaign. Two years are not enough to prove seasonality.

SELECT
    DENSE_RANK() OVER (ORDER BY collected_amount DESC) AS position,
    TO_CHAR(month, 'Mon YYYY') AS month,
    collected_amount,
    individual_gifts,
    campaigns_launched
FROM analytics.v_monthly_funding
WHERE is_stable_window
ORDER BY position
LIMIT 6;
