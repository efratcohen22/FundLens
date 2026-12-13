-- question: What is donor retention between comparable periods?
-- logic: Person-level retention is N/A. The query compares the returning backer share of campaigns launched in two matching ten-month windows, and also shows the median campaign so that one very large campaign cannot drive the result.
-- finding: The returning backer share was stable: 29.7% and then 30.7%. The median campaign rose from 21.1% to 26.3%.
-- limits: This is a change in campaign composition, not a retention rate. Different campaigns ran in each period.

WITH windows (period, date_from, date_to) AS (
    VALUES ('May 2017 - Feb 2018', DATE '2017-05-01', DATE '2018-02-28'),
           ('May 2018 - Feb 2019', DATE '2018-05-01', DATE '2019-02-28')
)
SELECT
    w.period,
    COUNT(*) AS campaigns_with_split,
    SUM(c.new_backers + c.returning_backers) AS backers,
    ROUND(100.0 * SUM(c.returning_backers) / SUM(c.new_backers + c.returning_backers), 1)
        AS returning_share_pct,
    ROUND((100 * PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY c.returning_backers::numeric / NULLIF(c.new_backers + c.returning_backers, 0)
    ))::numeric, 1) AS median_campaign_share_pct
FROM windows w
JOIN analytics.v_campaigns c ON c.published_date BETWEEN w.date_from AND w.date_to
WHERE c.new_backers IS NOT NULL
GROUP BY w.period
ORDER BY w.period;
