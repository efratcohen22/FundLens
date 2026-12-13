-- question: How many identifiable donors were acquired each month?
-- logic: Distinct donors cannot be counted, so the query uses Goteo's own count of new backers, by campaign launch month. FILTER keeps campaigns without a published split out of the total and reports how many there are.
-- finding: Goteo reports 36,951 new backers. March 2018, the busiest launch month, brought the most (4,358).
-- limits: New means a new Goteo account, not a first-ever donor. 76 campaigns have no published split. Months follow the campaign launch date, not the gift date.

SELECT
    published_month AS launch_month,
    COUNT(*) AS campaigns,
    COUNT(*) FILTER (WHERE new_backers IS NULL) AS campaigns_without_split,
    SUM(new_backers) AS new_backers,
    SUM(SUM(new_backers)) OVER (ORDER BY published_month) AS running_total
FROM analytics.v_campaigns
GROUP BY published_month
ORDER BY published_month;
