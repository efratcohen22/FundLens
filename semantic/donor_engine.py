"""Donor-level analytics for sources that DO carry a persistent donor ID.

Goteo's published donor code cannot link two gifts by one person, so none of
this runs on Goteo data: `require_persistent_ids` refuses. The module exists
because a real CRM extract would have such IDs, and it is tested against a small
synthetic ledger (tests/fixtures/donor_ledger.csv) that never reaches the
warehouse, the dashboards or the assistant.

Expected relation: donor_ledger(donor_id, gift_date, amount).
"""

from __future__ import annotations

RETENTION_SQL = """
-- Of the donors active in the prior period, how many gave again in the current one?
WITH prior AS (
    SELECT DISTINCT donor_id FROM donor_ledger WHERE gift_date BETWEEN :prior_start AND :prior_end
),
current_period AS (
    SELECT DISTINCT donor_id FROM donor_ledger WHERE gift_date BETWEEN :current_start AND :current_end
)
SELECT COUNT(*)                                             AS prior_donors,
       COUNT(c.donor_id)                                    AS retained_donors,
       COUNT(c.donor_id)::numeric / NULLIF(COUNT(*), 0)     AS retention_rate
FROM prior p
LEFT JOIN current_period c USING (donor_id)
"""

COHORT_SQL = """
-- Cohort = year of the first observed gift. Cells after :observed_until are NULL,
-- because an unfinished year must not look like lost donors.
WITH firsts AS (
    SELECT donor_id, EXTRACT(YEAR FROM MIN(gift_date))::int AS cohort_year
    FROM donor_ledger GROUP BY donor_id
),
activity AS (
    SELECT DISTINCT l.donor_id, f.cohort_year,
           EXTRACT(YEAR FROM l.gift_date)::int - f.cohort_year AS years_since
    FROM donor_ledger l JOIN firsts f USING (donor_id)
),
size AS (SELECT cohort_year, COUNT(*) AS donors FROM firsts GROUP BY cohort_year)
SELECT s.cohort_year, s.donors, n AS years_since,
       CASE WHEN make_date(s.cohort_year + n, 12, 31) <= :observed_until
            THEN COUNT(a.donor_id)::numeric / s.donors END AS retained_share
FROM size s
CROSS JOIN generate_series(0, :max_years) AS n
LEFT JOIN activity a ON a.cohort_year = s.cohort_year AND a.years_since = n
GROUP BY s.cohort_year, s.donors, n
ORDER BY s.cohort_year, n
"""

LIFECYCLE_SQL = """
-- LAG measures the silence before every gift. A gap longer than :lapse_days means
-- the donor had lapsed and this gift reactivated them.
WITH gaps AS (
    SELECT donor_id, gift_date,
           gift_date - LAG(gift_date) OVER (PARTITION BY donor_id ORDER BY gift_date) AS gap_days
    FROM donor_ledger
),
per_donor AS (
    SELECT donor_id, COUNT(*) AS gifts, MAX(gift_date) AS last_gift,
           COUNT(*) FILTER (WHERE gap_days > :lapse_days) AS reactivations
    FROM gaps GROUP BY donor_id
),
flags AS (
    SELECT *, CAST(:observed_until AS date) - last_gift > :lapse_days AS is_lapsed FROM per_donor
)
SELECT COUNT(*)                                                          AS donors,
       AVG((gifts >= 2)::int)                                            AS repeat_rate,
       COUNT(*) FILTER (WHERE is_lapsed)                                 AS lapsed_donors,
       COUNT(*) FILTER (WHERE reactivations > 0)                         AS reactivated_donors,
       COUNT(*) FILTER (WHERE reactivations > 0)::numeric
           / NULLIF(COUNT(*) FILTER (WHERE reactivations > 0 OR is_lapsed), 0) AS reactivation_rate
FROM flags
"""

RFM_SQL = """
-- Scores 1-5 per dimension. Recency is measured from the end of the data, not from today.
WITH base AS (
    SELECT donor_id, CAST(:observed_until AS date) - MAX(gift_date) AS recency_days,
           COUNT(*) AS frequency, SUM(amount) AS monetary
    FROM donor_ledger GROUP BY donor_id
),
scored AS (
    SELECT *,
           NTILE(5) OVER (ORDER BY recency_days DESC, donor_id) AS r,
           NTILE(5) OVER (ORDER BY frequency, donor_id)         AS f,
           NTILE(5) OVER (ORDER BY monetary, donor_id)          AS m
    FROM base
)
SELECT *, CASE WHEN r >= 4 AND f >= 4 AND m >= 4 THEN 'Champions'
               WHEN r >= 4 AND f <= 2            THEN 'New or occasional'
               WHEN r <= 2 AND f >= 4            THEN 'At risk'
               WHEN r <= 2                       THEN 'Dormant'
               ELSE 'Regular' END AS segment
FROM scored
ORDER BY donor_id
"""


class DonorIdentityError(RuntimeError):
    """The source cannot support person-level analysis."""


def require_persistent_ids(donor_id_scope: str) -> None:
    """Gate in front of every query above. The scope comes from the ETL's identity test."""
    if donor_id_scope != "persistent":
        raise DonorIdentityError(
            f"Donor IDs are '{donor_id_scope}'. Retention, cohorts, reactivation and RFM need "
            "an ID that stays the same for one person across gifts."
        )
