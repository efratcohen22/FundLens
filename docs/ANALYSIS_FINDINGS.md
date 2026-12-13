# Analysis Findings

Goteo, 487 campaigns launched from February 2017, euros. Each finding names its evidence and its limits.
Queries and full results are in [SQL_ANALYSIS.md](SQL_ANALYSIS.md), charts in the
[notebook](../notebooks/01_exploratory_analysis.ipynb).

## Headline figures

| Metric | Value | | Metric | Value |
|---|---:|---|---|---:|
| Collected funding | €3,395,628 | | Campaigns | 487 |
| Pledged funding | €3,497,497 | | Success rate | 84.8% |
| Individual contributions | €3,123,925 | | Pledged against minimum goals | 118.9% |
| Institutional matching | €271,703 (8.0%) | | Average days to goal | 29.5 |
| Average and median gift | €54.20, €25 | | Returning backer share | 30.8% |
| Growth, ten comparable months | +22.6% | | Donor retention | Not in the data |

The average and the median cover the 57,640 collected gifts from individuals.

## Findings

### 1. The first week separates campaigns better than anything else here
| Share of minimum goal after 7 days | Campaigns | Succeeded |
|---|---:|---:|
| Under 10% | 104 | 53.8% |
| 10 to 20% | 98 | 80.6% |
| 20 to 30% | 83 | 92.8% |
| 30% and more | 202 | 99.5% |

Limits: strong campaigns may simply start well. The table describes risk. It does not prove that extra early promotion raises success.

### 2. Revenue depends on large gifts
Gifts of €100 and more are 13.9% of gifts and 56.2% of individual money. The largest 10% of gifts bring 48.9%.
Limits: these are gifts, not donors. One person may have made several of them.

### 3. Campaigns rarely end just short
Only 31 campaigns finished between 25% and 99% of their goal. Most either pass it or stay far below.
Limits: the all-or-nothing rule itself creates this pattern, because supporters push a campaign over the line.

### 4. Match-funding goes together with success
| Type | Campaigns | Success | Pledged against goal |
|---|---:|---:|---:|
| Standard | 391 | 82.6% | 112.3% |
| Live match-funding | 74 | 91.9% | 128.5% |
| End-of-campaign matcher | 22 | 100.0% | 204.2% |

Limits: calls select their campaigns, and an end-of-campaign matcher joins only campaigns that are doing well. The last group is also small.

### 5. Quiet periods are normal
151 campaigns went more than 14 days without an individual gift, and 92.1% of them still succeeded.

### 6. Growth is real inside the comparable window
March 2018 was the strongest month (€321,141). May 2018 to February 2019 raised 22.6% more than the same months a year earlier.
Limits: one comparison of two periods. It cannot show a long-term trend.

## Recommendations

| Recommendation | Evidence | Who would act | How to check it |
|---|---|---|---|
| Review every campaign on day 7 and offer help when it is under 10% of its goal | Finding 1, 104 campaigns | Campaign advisers | Offer help to a random half and compare success |
| Give gifts of €100 and more a personal thank-you and follow-up | Finding 2 | Donor relations | Second-gift rate, which needs a persistent donor ID |
| Do not raise an alarm for silence alone after a good start | Finding 5 | Campaign advisers | False alarms per month |
| Record how match-funding campaigns are selected | Finding 4 | Partnerships | Compare with similar campaigns that were not selected |
| Publish or keep a stable, pseudonymous donor ID | See below | Data team | Share of gifts linked to a returning donor |

## What the data cannot say

Retention, repeat giving, cohorts of donors, reactivation and lifetime value need an identifier that stays with a
person. This dataset does not have one: 60,754 donor codes form exactly 60,754 runs of neighboring rows. See
[LIMITATIONS.md](LIMITATIONS.md).
