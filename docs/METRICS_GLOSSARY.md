# Metrics Glossary

Generated from [semantic/metrics/metrics.yaml](../semantic/metrics/metrics.yaml) by `python scripts/build_reference_docs.py`. The API, the assistant and Power BI use the same file, so this page describes exactly what they calculate.

- **Supported**: Calculated directly from the data.
- **Proxy**: The closest honest substitute. Read its limits before quoting it.
- **Unsupported**: Not in the data. FundLens explains why and never shows a number.

| Metric | Status | Unit | Group |
|---|---|---|---|
| [Total Collected Funding](#total-collected-funding) | supported | eur | Funding |
| [Gross Pledged Funding](#gross-pledged-funding) | supported | eur | Funding |
| [Individual Contributions](#individual-contributions) | supported | eur | Funding |
| [Institutional Matching Contributions](#institutional-matching-contributions) | supported | eur | Funding |
| [Matching Contribution Share](#matching-contribution-share) | supported | percent | Funding |
| [Refund Rate](#refund-rate) | supported | percent | Funding |
| [Funding Growth Rate](#funding-growth-rate) | supported | percent | Funding |
| [Total Donations](#total-donations) | supported | count | Gifts |
| [Average Donation Amount](#average-donation-amount) | supported | eur2 | Gifts |
| [Median Donation Amount](#median-donation-amount) | supported | eur2 | Gifts |
| [Anonymous Donation Share](#anonymous-donation-share) | supported | percent | Gifts |
| [Top 10% Gift Concentration](#top-10-gift-concentration) | proxy | percent | Gifts |
| [Campaigns Launched](#campaigns-launched) | supported | count | Campaigns |
| [Campaign Success Rate](#campaign-success-rate) | supported | percent | Campaigns |
| [Campaign Goal Achievement](#campaign-goal-achievement) | supported | percent | Campaigns |
| [Average Days to Goal](#average-days-to-goal) | supported | number | Campaigns |
| [Campaign Backers](#campaign-backers) | proxy | count | Backers |
| [New Backers](#new-backers) | proxy | count | Backers |
| [Returning Backers](#returning-backers) | proxy | count | Backers |
| [Returning Backer Share](#returning-backer-share) | proxy | percent | Backers |
| [Gifts per Backer](#gifts-per-backer) | proxy | number | Backers |
| [Identifiable Donors](#identifiable-donors) | unsupported | count | Donors |
| [Active Donors](#active-donors) | unsupported | count | Donors |
| [Donor Retention Rate](#donor-retention-rate) | unsupported | percent | Donors |
| [Repeat Donation Rate](#repeat-donation-rate) | unsupported | percent | Donors |
| [Donor Reactivation Rate](#donor-reactivation-rate) | unsupported | percent | Donors |
| [Donor Revenue Concentration](#donor-revenue-concentration) | unsupported | percent | Donors |
| [Historical Donor Value](#historical-donor-value) | unsupported | eur2 | Donors |
| [Campaign ROI](#campaign-roi) | unsupported | percent | Not in the data |
| [Marketing Conversion Rate](#marketing-conversion-rate) | unsupported | percent | Not in the data |
| [Donor Acquisition Cost](#donor-acquisition-cost) | unsupported | eur2 | Not in the data |

## Total Collected Funding

Money that Goteo actually transferred to campaigns, from individuals and matching institutions.

| | |
|---|---|
| Status | supported |
| Formula | SUM(amount) where status = Collected |
| Filters | status = Collected |
| Exclusions | Returned and returned-to-wallet donations |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Covers the 487 campaigns in the published dataset, not all Goteo activity. |

```sql
-- analytics.v_donations
COALESCE(SUM(amount_eur) FILTER (WHERE is_collected), 0)
```

```dax
Total Collected Funding =
CALCULATE ( SUM ( 'Donations'[Amount] ), 'Donation Status'[Is Collected] = TRUE () )
```

## Gross Pledged Funding

Everything promised to campaigns, including money later returned because a campaign missed its goal.

| | |
|---|---|
| Status | supported |
| Formula | SUM(amount), all statuses |
| Filters | none |
| Exclusions | none |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Not revenue. Goteo is all-or-nothing, so pledges to failed campaigns are refunded. |

```sql
-- analytics.v_donations
COALESCE(SUM(amount_eur), 0)
```

```dax
Gross Pledged Funding =
SUM ( 'Donations'[Amount] )
```

## Individual Contributions

Collected money given by people, without institutional matches.

| | |
|---|---|
| Status | supported |
| Formula | SUM(amount) where status = Collected and type = individual |
| Filters | status = Collected; type = individual |
| Exclusions | Rows flagged D_MATCHES = SI |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Includes top-ups by the institution ahoracomparte, which the source does not flag as matches. |

```sql
-- analytics.v_donations
COALESCE(SUM(amount_eur) FILTER (WHERE is_collected AND donation_type = 'individual'), 0)
```

```dax
Individual Contributions =
CALCULATE ( [Total Collected Funding], 'Donations'[Donation Type] = "individual" )
```

## Institutional Matching Contributions

Collected money added by institutions to match individual gifts during match-funding calls.

| | |
|---|---|
| Status | supported |
| Formula | SUM(amount) where status = Collected and type = institutional_match |
| Filters | status = Collected; type = institutional_match |
| Exclusions | The individual gift that triggered the match, so nothing is counted twice |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Lower bound. End-of-campaign top-ups by ahoracomparte are not flagged in the source. |

```sql
-- analytics.v_donations
COALESCE(SUM(amount_eur) FILTER (WHERE is_collected AND donation_type = 'institutional_match'), 0)
```

```dax
Institutional Matching Contributions =
CALCULATE ( [Total Collected Funding], 'Donations'[Donation Type] = "institutional_match" )
```

## Matching Contribution Share

Share of collected funding that came from institutional matches.

| | |
|---|---|
| Status | supported |
| Formula | Institutional matching / total collected |
| Denominator | Total collected funding |
| Filters | status = Collected |
| Exclusions | Returned donations |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Lower bound, for the same reason as institutional matching. |

```sql
-- analytics.v_donations
SUM(amount_eur) FILTER (WHERE is_collected AND donation_type = 'institutional_match') / NULLIF(SUM(amount_eur) FILTER (WHERE is_collected), 0)
```

```dax
Matching Contribution Share =
DIVIDE ( [Institutional Matching Contributions], [Total Collected Funding] )
```

## Refund Rate

Share of pledged money that went back to donors, to their bank or their Goteo wallet.

| | |
|---|---|
| Status | supported |
| Formula | Returned amount / gross pledged |
| Denominator | Gross pledged funding |
| Filters | none |
| Exclusions | none |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Driven by campaigns missing their goal, not by donor dissatisfaction. |

```sql
-- analytics.v_donations
COALESCE(SUM(amount_eur) FILTER (WHERE NOT is_collected), 0) / NULLIF(SUM(amount_eur), 0)
```

```dax
Refund Rate =
DIVIDE ( [Gross Pledged Funding] - [Total Collected Funding], [Gross Pledged Funding] )
```

## Funding Growth Rate

Change in collected funding between two comparable ten-month periods, May 2018-Feb 2019 against May 2017-Feb 2018.

| | |
|---|---|
| Status | supported |
| Formula | Collected in current window / collected in prior-year window - 1 |
| Denominator | Collected funding in the prior-year window |
| Filters | status = Collected; fixed comparison windows |
| Exclusions | Months with incomplete campaign coverage (Feb-Apr 2017 and Mar-Jun 2019) |
| Time grain | Fixed ten-month windows. The date filter does not apply. |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Reflects which campaigns ran in each window. It is not a like-for-like campaign comparison. |

```sql
-- analytics.v_donations
SUM(amount_eur) FILTER (WHERE is_collected AND donation_date BETWEEN DATE '2018-05-01' AND DATE '2019-02-28') / NULLIF(SUM(amount_eur) FILTER (WHERE is_collected AND donation_date BETWEEN DATE '2017-05-01' AND DATE '2018-02-28'), 0) - 1
```

```dax
Funding Growth Rate =
DIVIDE ( [Collected Current Window], [Collected Prior Window] ) - 1
```

## Total Donations

Number of individual gifts whose money was collected.

| | |
|---|---|
| Status | supported |
| Formula | COUNT(rows) where status = Collected and type = individual |
| Filters | status = Collected; type = individual |
| Exclusions | Institutional match rows and returned gifts |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | The source paper quotes 55,419 donations; that number is the sum of campaign backers. |

```sql
-- analytics.v_donations
COUNT(*) FILTER (WHERE is_collected AND donation_type = 'individual')
```

```dax
Total Donations =
CALCULATE ( COUNTROWS ( 'Donations' ), 'Donation Status'[Is Collected] = TRUE (), 'Donations'[Donation Type] = "individual" ) + 0
```

## Average Donation Amount

Mean collected individual gift.

| | |
|---|---|
| Status | supported |
| Formula | Individual contributions / total donations |
| Denominator | Total donations |
| Filters | status = Collected; type = individual |
| Exclusions | Institutional matches and returned gifts |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | A few very large gifts pull the mean up. Read it together with the median. |

```sql
-- analytics.v_donations
AVG(amount_eur) FILTER (WHERE is_collected AND donation_type = 'individual')
```

```dax
Average Donation Amount =
DIVIDE ( [Individual Contributions], [Total Donations] )
```

## Median Donation Amount

The middle collected individual gift. Half are smaller, half are larger.

| | |
|---|---|
| Status | supported |
| Formula | 50th percentile of collected individual gifts |
| Filters | status = Collected; type = individual |
| Exclusions | Institutional matches and returned gifts |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Gifts cluster at round amounts, so the median moves in steps. |

```sql
-- analytics.v_donations
PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount_eur) FILTER (WHERE is_collected AND donation_type = 'individual')
```

```dax
Median Donation Amount =
CALCULATE ( MEDIAN ( 'Donations'[Amount] ), 'Donation Status'[Is Collected] = TRUE (), 'Donations'[Donation Type] = "individual" )
```

## Anonymous Donation Share

Share of individual gifts where the donor chose to be anonymous.

| | |
|---|---|
| Status | supported |
| Formula | Anonymous individual gifts / individual gifts, all statuses |
| Denominator | Individual gifts, all statuses |
| Filters | type = individual |
| Exclusions | Institutional matches |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Counts gifts, not people. Anonymous gifts stay in every funding total. |

```sql
-- analytics.v_donations
COUNT(*) FILTER (WHERE is_anonymous AND donation_type = 'individual')::numeric / NULLIF(COUNT(*) FILTER (WHERE donation_type = 'individual'), 0)
```

```dax
Anonymous Donation Share =
DIVIDE ( CALCULATE ( COUNTROWS ( 'Donations' ), 'Donations'[Is Anonymous] = TRUE (), 'Donations'[Donation Type] = "individual" ), CALCULATE ( COUNTROWS ( 'Donations' ), 'Donations'[Donation Type] = "individual" ) )
```

## Top 10% Gift Concentration

Share of individual contributions that comes from the largest 10% of gifts.

| | |
|---|---|
| Status | proxy |
| Formula | SUM(largest 10% of collected individual gifts) / individual contributions |
| Denominator | Individual contributions |
| Filters | status = Collected; type = individual |
| Exclusions | Institutional matches and returned gifts |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Measures concentration across gifts, not donors, because donors cannot be linked. |

```sql
-- analytics.v_donations
SUM(amount_eur) FILTER (WHERE gift_rank <= CEIL(0.10 * gift_total)) / NULLIF(SUM(amount_eur), 0)
```

```dax
Top 10% Gift Concentration =
VAR Gifts = CALCULATETABLE ( 'Donations', 'Donation Status'[Is Collected] = TRUE (), 'Donations'[Donation Type] = "individual" ) VAR N = ROUNDUP ( 0.1 * COUNTROWS ( Gifts ), 0 ) VAR Cutoff = MINX ( TOPN ( N, Gifts, 'Donations'[Amount], DESC ), 'Donations'[Amount] ) VAR Above = FILTER ( Gifts, 'Donations'[Amount] > Cutoff ) RETURN DIVIDE ( SUMX ( Above, 'Donations'[Amount] ) + ( N - COUNTROWS ( Above ) ) * Cutoff, SUMX ( Gifts, 'Donations'[Amount] ) )
```

## Campaigns Launched

Campaigns published in the period.

| | |
|---|---|
| Status | supported |
| Formula | COUNT(campaigns) |
| Filters | none |
| Exclusions | none |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | The date filter uses the campaign's launch date. |

```sql
-- analytics.v_campaigns
COUNT(*)
```

```dax
Campaigns Launched =
COUNTROWS ( 'Campaign Results' ) + 0
```

## Campaign Success Rate

Share of campaigns that Goteo marked as funded.

| | |
|---|---|
| Status | supported |
| Formula | Funded campaigns / campaigns launched |
| Denominator | Campaigns launched |
| Filters | none |
| Exclusions | none |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Goteo screens projects before launch, so the rate does not carry over to other platforms. Two campaigns are marked funded below their goal. |

```sql
-- analytics.v_campaigns
COUNT(*) FILTER (WHERE is_successful)::numeric / NULLIF(COUNT(*), 0)
```

```dax
Campaign Success Rate =
DIVIDE ( CALCULATE ( COUNTROWS ( 'Campaign Results' ), 'Campaign'[Is Successful] = TRUE () ) + 0, COUNTROWS ( 'Campaign Results' ) )
```

## Campaign Goal Achievement

Pledged money as a share of the minimum goals.

| | |
|---|---|
| Status | supported |
| Formula | SUM(pledged) / SUM(minimum goal) |
| Denominator | Sum of minimum goals |
| Filters | none |
| Exclusions | none |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | A ratio of sums, so large campaigns weigh more. It can exceed 100%. |

```sql
-- analytics.v_campaigns
SUM(pledged_amount) / NULLIF(SUM(min_goal), 0)
```

```dax
Campaign Goal Achievement =
DIVIDE ( [Gross Pledged by Launch], SUM ( 'Campaign Results'[Minimum Goal] ) )
```

## Average Days to Goal

Mean number of days from launch until the minimum goal was reached.

| | |
|---|---|
| Status | supported |
| Formula | AVG(days_to_goal) |
| Filters | goal was reached |
| Exclusions | Campaigns that missed the goal |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Campaigns that never reached the goal are left out |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Covers successful campaigns only, so it understates how hard funding is. |

```sql
-- analytics.v_campaigns
AVG(days_to_goal)
```

```dax
Average Days to Goal =
AVERAGE ( 'Campaign Results'[Days to Goal] )
```

## Campaign Backers

Backers per campaign, added up over campaigns. Goteo counts each person once per campaign.

| | |
|---|---|
| Status | proxy |
| Formula | SUM(backers) |
| Filters | none |
| Exclusions | none |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Someone who backs three campaigns counts three times. This is not a number of unique donors. |

```sql
-- analytics.v_campaigns
COALESCE(SUM(backers), 0)
```

```dax
Campaign Backers =
SUM ( 'Campaign Results'[Backers] ) + 0
```

## New Backers

Backers who opened their Goteo account during the campaign they supported, as reported by Goteo.

| | |
|---|---|
| Status | proxy |
| Formula | SUM(new_backers) |
| Filters | campaigns with a published split (411 of 487) |
| Exclusions | 76 campaigns that missed their goal, for which Goteo does not publish the split |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | New to the Goteo platform, not necessarily first-time charitable donors. |

```sql
-- analytics.v_campaigns
COALESCE(SUM(new_backers), 0)
```

```dax
New Backers =
SUM ( 'Campaign Results'[New Backers] ) + 0
```

## Returning Backers

Backers who already had a Goteo account before the campaign, as reported by Goteo.

| | |
|---|---|
| Status | proxy |
| Formula | SUM(returning_backers) |
| Filters | campaigns with a published split (411 of 487) |
| Exclusions | 76 campaigns that missed their goal |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Counted per campaign. The dates of earlier gifts are unknown. |

```sql
-- analytics.v_campaigns
COALESCE(SUM(returning_backers), 0)
```

```dax
Returning Backers =
SUM ( 'Campaign Results'[Returning Backers] ) + 0
```

## Returning Backer Share

Share of a campaign's backers who already belonged to the Goteo community.

| | |
|---|---|
| Status | proxy |
| Formula | Returning backers / (new + returning backers) |
| Denominator | New plus returning backers |
| Filters | campaigns with a published split (411 of 487) |
| Exclusions | 76 campaigns that missed their goal |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | The closest available signal of loyalty. It is not a retention rate, because it does not follow the same people over time. |

```sql
-- analytics.v_campaigns
SUM(returning_backers)::numeric / NULLIF(SUM(new_backers + returning_backers), 0)
```

```dax
Returning Backer Share =
DIVIDE ( [Returning Backers], [New Backers] + [Returning Backers] )
```

## Gifts per Backer

Average number of individual gifts a backer makes to the same campaign.

| | |
|---|---|
| Status | proxy |
| Formula | Individual gifts / campaign backers |
| Denominator | Campaign backers |
| Filters | none |
| Exclusions | Institutional match rows |
| Time grain | Any period; month is the smallest recommended grain |
| Missing values | Amounts are never null after validation |
| Zero denominator | Returns 0 when nothing matches; ratios return N/A when the denominator is 0 |
| Limits | Frequency inside one campaign only. Giving across campaigns cannot be observed. |

```sql
-- analytics.v_campaigns
SUM(individual_gifts)::numeric / NULLIF(SUM(backers), 0)
```

```dax
Gifts per Backer =
DIVIDE ( SUM ( 'Campaign Results'[Individual Gifts] ), [Campaign Backers] )
```

## Identifiable Donors

Number of distinct people who gave.

**Why it is not available.** D_USER is not a person identifier. It rises by one whenever the user differs from the previous row, so one person receives many codes.

**Use instead.** Campaign Backers.

## Active Donors

Distinct people who gave during the period.

**Why it is not available.** Donors cannot be recognised across gifts, so distinct people cannot be counted.

**Use instead.** Campaign Backers, Total Donations.

## Donor Retention Rate

Share of last period's donors who gave again in this period.

**Why it is not available.** Retention needs the same donor to be recognisable in two periods. The published donor code cannot do that.

**Use instead.** Returning Backer Share.

## Repeat Donation Rate

Share of donors with two or more gifts.

**Why it is not available.** A second gift by the same person cannot be linked to the first one.

**Use instead.** Gifts per Backer, Returning Backer Share.

## Donor Reactivation Rate

Share of lapsed donors who started giving again.

**Why it is not available.** Lapsed and reactivated donors can only be identified with a persistent donor ID.

**Use instead.** Returning Backer Share.

## Donor Revenue Concentration

Share of funding that comes from the top donors.

**Why it is not available.** Gifts cannot be added up per person.

**Use instead.** Top 10% Gift Concentration.

## Historical Donor Value

Total observed giving per donor.

**Why it is not available.** Gifts cannot be added up per person. It would also never be a predicted lifetime value.

**Use instead.** Average Donation Amount, Median Donation Amount.

## Campaign ROI

Return on campaign spending.

**Why it is not available.** The dataset has no campaign cost data.

**Use instead.** Campaign Goal Achievement.

## Marketing Conversion Rate

Share of visitors who donated.

**Why it is not available.** The dataset has no visitor, impression or email data.

**Use instead.** Campaign Success Rate.

## Donor Acquisition Cost

Spending needed to win one new donor.

**Why it is not available.** The dataset has no acquisition spending.

**Use instead.** New Backers.
