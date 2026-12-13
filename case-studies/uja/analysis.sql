-- Runs on an in-memory SQLite database built from data/*.csv by analyze.py.
-- Amounts are whole US dollars. `audit` has one row per fiscal year, UJA-Federation column only.

-- name: setup
CREATE VIEW audit AS
SELECT
    fiscal_year,
    MAX(CASE WHEN line_key = 'annual_giving_unrestricted' THEN amount_usd END)
        + MAX(CASE WHEN line_key = 'annual_giving_restricted' THEN amount_usd END) AS annual_giving,
    MAX(CASE WHEN line_key = 'legacies_unrestricted' THEN amount_usd END)
        + MAX(CASE WHEN line_key = 'legacies_restricted' THEN amount_usd END) AS bequests,
    COALESCE(MAX(CASE WHEN line_key = 'israel_emergency' THEN amount_usd END), 0) AS israel_emergency,
    MAX(CASE WHEN line_key = 'contributions_unrestricted' THEN amount_usd END)
        + MAX(CASE WHEN line_key = 'contributions_restricted' THEN amount_usd END) AS contributions,
    MAX(CASE WHEN line_key = 'related_unrestricted' THEN amount_usd END)
        + MAX(CASE WHEN line_key = 'related_restricted' THEN amount_usd END) AS from_related,
    MAX(CASE WHEN line_key = 'grants' THEN amount_usd END) AS grants,
    MAX(CASE WHEN line_key = 'program_total' THEN amount_usd END) AS program,
    MAX(CASE WHEN line_key = 'fundraising' THEN amount_usd END) AS fundraising,
    MAX(CASE WHEN line_key = 'management_general' THEN amount_usd END) AS management,
    MAX(CASE WHEN line_key = 'total_expenses' THEN amount_usd END) AS expenses,
    MAX(CASE WHEN line_key = 'event_costs' THEN amount_usd END) AS event_costs,
    MAX(CASE WHEN line_key = 'event_revenue' THEN amount_usd END) AS event_revenue,
    MAX(CASE WHEN line_key = 'donated_goods' THEN amount_usd END) AS donated_goods,
    MAX(CASE WHEN line_key = 'donor_designation' THEN amount_usd END) AS donor_designation,
    COALESCE(MAX(CASE WHEN line_key = 'dissolution_distribution' THEN amount_usd END), 0) AS dissolution,
    MAX(CASE WHEN line_key = 'net_assets_begin' THEN amount_usd END) AS net_assets_begin,
    MAX(CASE WHEN line_key = 'net_assets_end' THEN amount_usd END) AS net_assets_end
FROM audited_lines
WHERE scope = 'UJA-Federation'
GROUP BY fiscal_year;

-- name: long_run
-- title: Fifteen years of Form 990
-- note: USD millions. Growth is year over year.
SELECT
    fiscal_year,
    ROUND(contributions / 1e6, 1) AS contributions_m,
    ROUND(100.0 * contributions / LAG(contributions) OVER w - 100, 1) AS growth_pct,
    ROUND(total_revenue / 1e6, 1) AS revenue_m,
    ROUND(total_expenses / 1e6, 1) AS expenses_m,
    ROUND((total_revenue - total_expenses) / 1e6, 1) AS surplus_m,
    ROUND(net_assets / 1e6, 1) AS net_assets_m
FROM form_990
WINDOW w AS (ORDER BY fiscal_year)
ORDER BY fiscal_year;

-- name: underlying_giving
-- title: Outside contributions with and without the Israel Emergency campaign
-- note: USD millions. Outside contributions exclude transfers from related organizations. The emergency figure is printed before the provision for uncollectible pledges, so the underlying figure is slightly understated.
SELECT
    fiscal_year,
    ROUND((contributions - from_related) / 1e6, 1) AS outside_contributions_m,
    ROUND(israel_emergency / 1e6, 1) AS israel_emergency_m,
    ROUND((contributions - from_related - israel_emergency) / 1e6, 1) AS underlying_m,
    ROUND(100.0 * (contributions - from_related - israel_emergency)
        / LAG(contributions - from_related - israel_emergency) OVER w - 100, 1) AS underlying_growth_pct,
    ROUND(annual_giving / 1e6, 1) AS annual_giving_m,
    ROUND(bequests / 1e6, 1) AS bequests_m
FROM audit
WINDOW w AS (ORDER BY fiscal_year)
ORDER BY fiscal_year;

-- name: spending
-- title: Where the money goes
-- note: Shares of total expenses, UJA-Federation column, before transfers to related entities.
SELECT
    fiscal_year,
    ROUND(expenses / 1e6, 1) AS expenses_m,
    ROUND(grants / 1e6, 1) AS grants_m,
    ROUND(100.0 * program / expenses, 1) AS program_pct,
    ROUND(100.0 * fundraising / expenses, 1) AS fundraising_pct,
    ROUND(100.0 * management / expenses, 1) AS management_pct
FROM audit
ORDER BY fiscal_year;

-- name: cost_to_raise
-- title: Cost to raise a dollar
-- note: Fundraising expense in US cents per dollar of outside contributions. Event and mission costs are reported separately and not included.
SELECT
    fiscal_year,
    ROUND(fundraising / 1e6, 1) AS fundraising_m,
    ROUND(100.0 * fundraising / (contributions - from_related), 1) AS cents_per_dollar,
    ROUND(100.0 * fundraising / (contributions - from_related - israel_emergency), 1)
        AS cents_without_emergency
FROM audit
ORDER BY fiscal_year;

-- name: consolidation
-- title: Why the consolidated totals must not be used for UJA alone
-- note: USD millions. Grants line, note 10 of each statement.
SELECT
    fiscal_year,
    ROUND(MAX(CASE WHEN scope = 'UJA-Federation' THEN amount_usd END) / 1e6, 1) AS uja_grants_m,
    ROUND(MAX(CASE WHEN scope = 'Jewish Communal Fund' THEN amount_usd END) / 1e6, 1) AS communal_fund_m,
    ROUND(MAX(CASE WHEN scope = 'Consolidated total' THEN amount_usd END) / 1e6, 1) AS consolidated_m,
    ROUND(1.0 * MAX(CASE WHEN scope = 'Consolidated total' THEN amount_usd END)
        / MAX(CASE WHEN scope = 'UJA-Federation' THEN amount_usd END), 1) AS overstated_times
FROM audited_lines
WHERE line_key = 'grants'
GROUP BY fiscal_year
ORDER BY fiscal_year;

-- name: reconciliation
-- title: Audited statements reconciled to Form 990
-- note: USD thousands. The five differences were found by matching amounts line by line; the reading is ours. Form 990 nets event costs only against event revenue, leaves out donated services and donor re-designations, and counts the FY2024 dissolution of the Gruss Funds as a contribution.
SELECT
    a.fiscal_year,
    ROUND(a.contributions / 1e3) AS audited_contributions,
    ROUND(a.dissolution / 1e3) AS plus_dissolution,
    ROUND(-(a.event_costs + a.event_revenue) / 1e3) AS plus_net_event_cost,
    ROUND(-a.donated_goods / 1e3) AS less_donated_goods,
    ROUND(a.donor_designation / 1e3) AS less_redesignation,
    ROUND((a.contributions + a.dissolution - a.event_costs - a.event_revenue
        - a.donated_goods + a.donor_designation) / 1e3) AS expected_990,
    ROUND(f.contributions / 1e3) AS reported_990,
    ROUND((f.contributions - (a.contributions + a.dissolution - a.event_costs - a.event_revenue
        - a.donated_goods + a.donor_designation)) / 1e3) AS contributions_gap,
    ROUND((f.net_assets - a.net_assets_end) / 1e3) AS net_assets_gap,
    ROUND((f.total_expenses - a.expenses) / 1e3) AS expenses_gap
FROM audit AS a
INNER JOIN form_990 AS f ON a.fiscal_year = f.fiscal_year
ORDER BY a.fiscal_year;
