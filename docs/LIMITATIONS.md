# Limitations

## The data

1. **No donor identity.** The donor code rises by one each time the donor changes between neighboring rows. In the
   file, 2,489 steps are 0, 60,753 are exactly 1, and none is anything else. Retention, repeat rate, donor cohorts,
   reactivation, RFM and lifetime value are therefore not reported. Substitutes carry their own names: campaign
   backers, returning backer share, gift bands and campaign launch cohorts.
2. **Backers are unique within one campaign.** The total of 55,419 counts a person once for each campaign supported.
3. **Part of Goteo, not all of it.** 10,289 donation rows (€598,440) belong to 56 projects that are missing from the
   campaign file. They are quarantined.
4. **Short and old.** February 2017 to June 2019, with full coverage only from May 2017 to February 2019.
5. **The backer split is missing for 76 campaigns**, all of which missed their goal. The returning share describes the others.
6. **No cost or marketing data.** Campaign ROI, conversion rate and acquisition cost cannot be calculated.

## The analysis

- The findings are associations. Nothing here was an experiment.
- Some groups are small. The app fades groups under 30 campaigns and says why.
- Success is Goteo's own status. Two campaigns marked as funded are slightly under their minimum goal in the data.

## The software

- **The live Claude path has not been run against the real API**, because no key was available. It is covered by tests
  with a stand-in client. All published accuracy figures are for the rule-based demo mode.
- **Docker and CI have not been run.** Docker is not installed on the development machine and the repository has not
  been published. The files pass a syntax check, and the API was run from a clean folder holding only the files the image copies.
- **Power BI was tested in CSV mode.** PostgreSQL mode uses the same queries and columns but was not opened, because
  it needs the user to enter database credentials in Desktop. The report was not published to the Power BI service.
- Access control is one shared token, without user accounts or roles. The rate limit and cache live in one process.
- The assistant answers questions that the metric catalog covers, in English, with at most one dimension at a time.
- Screen-reader support was checked with automated rules and keyboard tests, not with people who use one.

## The UJA case study

Its own limits are in [its README](../case-studies/uja/README.md#limits). It describes public totals only.
