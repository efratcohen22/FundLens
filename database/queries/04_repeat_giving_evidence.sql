-- question: What percentage of donors made repeat donations?
-- logic: The repeat donation rate is N/A. The query reports the two quantities the data does support: gifts per backer inside a campaign, and the share of backers who already had a Goteo account.
-- finding: The repeat donation rate cannot be calculated. Inside a campaign, backers give 1.08 gifts on average, and 30.8% of backers were already in the Goteo community.
-- limits: Neither proxy follows a person over time, so neither should be labelled retention.

SELECT
    'Repeat donation rate (per person)'              AS measure,
    NULL::numeric                                    AS value,
    'N/A: donors cannot be linked across gifts'      AS status
UNION ALL
SELECT 'Gifts per backer within a campaign',
       ROUND(SUM(individual_gifts)::numeric / SUM(backers), 3), 'proxy'
FROM analytics.v_campaigns
UNION ALL
SELECT 'Returning backer share, %',
       ROUND(100.0 * SUM(returning_backers) / SUM(new_backers + returning_backers), 1), 'proxy'
FROM analytics.v_campaigns;
