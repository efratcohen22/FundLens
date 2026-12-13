-- question: How much funding was collected each month?
-- logic: LAG compares each month with the previous one. A three-month moving average smooths launch spikes. Growth is only shown inside the stable window, where campaign coverage is complete.
-- finding: Collected funding ran between about EUR 48k (Aug 2017) and EUR 321k (Mar 2018) per month. Activity dips every summer and peaks in spring and autumn.
-- limits: Feb-Apr 2017 and Mar-Jun 2019 are incomplete and must not be read as growth or decline.

SELECT
    month,
    collected_amount,
    ROUND(AVG(collected_amount) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0)
        AS moving_avg_3m,
    CASE WHEN is_stable_window AND LAG(is_stable_window) OVER (ORDER BY month)
         THEN ROUND(100 * (collected_amount / NULLIF(LAG(collected_amount) OVER (ORDER BY month), 0) - 1), 1)
    END AS growth_pct,
    is_stable_window
FROM analytics.v_monthly_funding
ORDER BY month;
