# Case study: what UJA-Federation of New York's public filings show

Independent analysis of public documents, written as a portfolio exercise. It was not commissioned,
reviewed or endorsed by UJA-Federation of New York, and the author has no access to its internal data.
All amounts are US dollars. Fiscal years end June 30. This folder shares no data with the Goteo project
in the rest of the repository.

## The short version

1. **Contributions doubled in fiscal 2024**, from $209.2 million to $424.2 million (Form 990). The Israel
   Emergency campaign brought $178.9 million of it.
2. **The base grew a year later.** Without the emergency campaign and transfers from related organizations,
   giving was $178.4 million in 2023, $172.6 million in 2024 and $215.5 million in 2025, up 24.9% in the last year.
3. **The fall in fundraising cost in 2024 was not an efficiency gain.** It cost 10.6 cents to raise a dollar,
   against 19.5 the year before. Without the emergency campaign it would have been 21.7.
4. **Spending followed the money.** Grants rose from $185.3 million in 2023 to $275.9 million in 2025, and the
   program share of expenses from 78.4% to 82.5%.
5. **Bequests went the other way**, from $43.5 million in 2022 to $27.7 million in 2025.

![Contributions by fiscal year](charts/contributions.png)
![Giving with and without the emergency campaign](charts/underlying_giving.png)
![Fundraising cost per dollar](charts/cost_to_raise.png)

## The trap in these statements

The audited totals are *consolidated*. They include the Jewish Communal Fund, which sponsors donor-advised
funds, and other related entities. Consolidated grants were $1,258.9 million in fiscal 2025. UJA-Federation
itself awarded $275.9 million, so quoting the total would overstate its grants 4.6 times.

Every figure here uses the UJA-Federation column of the consolidating statement. Two checks support that choice:

- Net assets in that column match Form 990 in all four years.
- Contributions match Form 990 to the nearest thousand dollars in all four years, after five differences:
  event costs, event revenue, donated services, donor re-designations, and, in 2024 only, $16.8 million
  received when the Gruss Funds were dissolved. The amounts match exactly; the explanation is my reading of the
  two reporting formats. The full bridge is in [ANALYSIS.md](ANALYSIS.md).

Expenses do not match exactly. Form 990 is $2.9 to $6.4 million higher each year, and these documents do not explain why.

## What I would ask next, and the data it needs

Public filings show totals. They cannot show who gave, so donor counts, retention and average gift are not
reported here, and nothing in this study should be read as an estimate of them.

| Question | Why it matters now | Data needed |
|---|---|---|
| How many first-time emergency donors from 2024 gave again in 2025? | They decide whether the higher base lasts | Donor ID, gift date, campaign, amount |
| Did existing donors add to their annual gift, or move it to the emergency campaign? | Giving outside the emergency campaign dipped 3.2% in 2024 | The same, for 2022 to 2025 |
| Is the 2025 growth broad, or a few large gifts? | Annual giving rose from $139.7 to $183.1 million | Gift sizes |
| Is the fall in bequests timing or trend? | Bequests are irregular, and four years is short | Planned-giving pipeline |

## Sources

| Document | What was used |
|---|---|
| [ProPublica Nonprofit Explorer, EIN 51-0172429](https://projects.propublica.org/nonprofits/organizations/510172429) and its [public API](https://projects.propublica.org/nonprofits/api/v2/organizations/510172429.json) | Form 990 totals, 2011 to 2025 |
| [Audited statements, fiscal 2022](https://www.ujafedny.org/api/v2/assets/Audited-Financial-Statements-FY2022.pdf) | PDF pages 5 and 6 |
| [Audited statements, fiscal 2023](https://www.ujafedny.org/api/v2/assets/Audited-Financial-Statements-FY23-v2-min.pdf) | PDF pages 5 and 6 |
| [Audited statements, fiscal 2024](https://www.ujafedny.org/api/v2/assets/Audited-Financial-Statements-FYE-6-30.pdf) | PDF pages 5 and 6 |
| [Audited statements, fiscal 2025](https://www.ujafedny.org/api/v2/assets/2025-Audited-Financial-Statements.pdf) | PDF pages 5 and 6 |

The script stops if EIN 51-0172429 does not belong to United Jewish Appeal-Federation of Jewish Philanthropies
of New York. Each row of `data/audited_lines.csv` names its document and page. The PDFs are not stored in this
repository; `data/documents.csv` has their links and checksums.

## Limits

- Four audited years are a short series. One of them holds an exceptional campaign.
- The emergency figure is printed before the provision for uncollectible pledges, so giving without it is slightly understated.
- Pledges count when they are made, not when the cash arrives.
- The 2025 Form 990 row was read from the ProPublica page on December 13, 2026, because its API did not list that
  year's details yet. Its revenue and assets are checked against the API's own summary.
- Cost to raise a dollar leaves out event and mission costs, which the statements show separately.

## Run it

```bash
python case-studies/uja/extract.py              # download the filings, write data/*.csv
python case-studies/uja/analyze.py              # SQL, checks, charts, ANALYSIS.md
python case-studies/uja/build_powerbi.py        # write the Power BI project
python case-studies/uja/validate_powerbi.py     # schemas and model load; add --live to compare DAX with SQL
```

`powerbi/UJA-Case-Study.pbip` opens in Power BI Desktop. Choose **Refresh now** the first time. Its data is
embedded, so there is nothing to configure.

![Giving and spending page](screenshots/02-giving-and-spending.jpg)
