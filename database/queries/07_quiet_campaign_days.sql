-- question: Which previously active donors became historically inactive?
-- logic: Donor inactivity is N/A. The closest supported question is when giving goes quiet. LEAD finds the next giving day of each campaign, and the gap is measured in days.
-- finding: Silences are normal. 151 campaigns went more than 14 days without an individual gift, and 92.1% of them still succeeded.
-- limits: Successful campaigns get a second 40-day round and therefore have more time for a long gap, so a gap does not cause success.

WITH giving_days AS (
    SELECT DISTINCT campaign_key, donation_date
    FROM analytics.v_donations
    WHERE donation_type = 'individual'
),
gaps AS (
    SELECT campaign_key,
           LEAD(donation_date) OVER (PARTITION BY campaign_key ORDER BY donation_date)
               - donation_date AS gap_days
    FROM giving_days
),
longest AS (
    SELECT campaign_key, MAX(gap_days) AS longest_gap FROM gaps GROUP BY campaign_key
)
SELECT
    CASE WHEN l.longest_gap IS NULL THEN '5 single giving day'
         WHEN l.longest_gap <= 3  THEN '1 up to 3 days'
         WHEN l.longest_gap <= 7  THEN '2 4-7 days'
         WHEN l.longest_gap <= 14 THEN '3 8-14 days'
         ELSE '4 over 14 days' END AS longest_silence,
    COUNT(*) AS campaigns,
    ROUND(100.0 * COUNT(*) FILTER (WHERE c.is_successful) / COUNT(*), 1) AS success_rate_pct
FROM longest l
JOIN analytics.v_campaigns c USING (campaign_key)
GROUP BY 1
ORDER BY 1;
