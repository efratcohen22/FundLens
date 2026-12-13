import { Link } from "react-router-dom";

import { COLORS, Legend, MonthlyColumns } from "../components/charts";
import { Figures } from "../components/Figures";
import { DataTable, PageTitle, Panel } from "../components/Panel";
import { Result } from "../components/states";
import { useApi } from "../lib/api";
import { useFilters } from "../lib/filters";
import { asMonth, asQuarter, count, euro, percent } from "../lib/format";
import type { BackerPoint, CohortCell, GiftBand } from "../lib/types";

const BACKERS = [
  { key: "new", name: "New backers", color: COLORS.teal },
  { key: "returning", name: "Returning backers", color: COLORS.ochre },
];
const SHARES = [
  { key: "share_of_gifts", name: "Share of gifts", color: COLORS.blue },
  { key: "share_of_amount", name: "Share of money", color: COLORS.teal },
] as const;

/** One hue, light to dark. The dark end stops where ink text still has a 4.5:1 contrast. */
function shade(share: number) {
  return { backgroundColor: `color-mix(in oklab, #45a094 ${Math.round(share * 100)}%, #eef6f5)` };
}

function CohortGrid({ cells }: { cells: CohortCell[] }) {
  const weeks = [...new Set(cells.map((c) => c.week))].sort((a, b) => a - b);
  const cohorts = [...new Set(cells.map((c) => c.launch_quarter))].sort();
  const find = new Map(cells.map((c) => [`${c.launch_quarter}|${c.week}`, c]));
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Launch cohorts">
      <table className="w-full min-w-[38rem] border-separate border-spacing-0.5 text-center text-xs">
        <thead>
          <tr className="text-slate">
            <th scope="col" className="pr-3 text-left font-semibold">Launch quarter</th>
            <th scope="col" className="pr-3 text-right font-semibold">Campaigns</th>
            {weeks.map((w) => (
              <th key={w} scope="col" className="font-semibold">{w === 0 ? "Week 1" : w + 1}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {cohorts.map((cohort) => (
            <tr key={cohort}>
              <th scope="row" className="pr-3 text-left font-normal whitespace-nowrap">{asQuarter(cohort)}</th>
              <td className="pr-3 text-right">{cells.find((c) => c.launch_quarter === cohort)?.campaigns}</td>
              {weeks.map((week) => {
                const cell = find.get(`${cohort}|${week}`);
                return cell ? (
                  <td key={week} className="rounded-xs py-1.5" style={shade(cell.cumulative_share)}
                    title={`${asQuarter(cohort)}: ${percent(cell.cumulative_share)} of the money had arrived by the end of week ${week + 1}`}>
                    {Math.round(cell.cumulative_share * 100)}%
                  </td>
                ) : (
                  <td key={week} />
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Donors() {
  const { query } = useFilters();
  const backers = useApi<BackerPoint[]>("/donors/backers", query);
  const segments = useApi<GiftBand[]>("/donors/segments", query);
  const cohorts = useApi<CohortCell[]>("/donors/cohorts");

  return (
    <>
      <PageTitle title="Donor intelligence">
        What the data shows about the people behind the gifts, and where it stops.
      </PageTitle>
      <aside className="mb-8 border-l-4 border-ochre bg-ochre-wash px-5 py-4">
        <h2 className="font-bold">Individual donors cannot be followed in this dataset</h2>
        <p className="mt-1 max-w-[80ch] text-sm">
          The published donor code counts runs of neighboring rows, not people. Someone who gives again later gets a new code. Retention, donor cohorts,
          RFM segments and donor value are therefore shown as N/A. Goteo’s own counts of new and returning backers per campaign are the closest
          substitute. <Link className="link" to="/methodology#donor-identity">How this was tested</Link>
        </p>
      </aside>
      <Figures page="donors" />
      <div className="grid gap-6 xl:grid-cols-5">
        <Panel
          className="xl:col-span-5"
          title="New and returning backers by launch month"
          note="Counted per campaign by Goteo: one person who backs three campaigns appears three times. Campaigns without a published split are left out."
          table={
            backers.data && (
              <DataTable
                caption="New and returning backers"
                rows={backers.data}
                columns={[
                  { head: "Launch month", cell: (r) => asMonth(r.month) },
                  { head: "New", num: true, cell: (r) => count(r.new_backers) },
                  { head: "Returning", num: true, cell: (r) => count(r.returning_backers) },
                  { head: "Returning share", num: true, cell: (r) => (r.returning_share === null ? "N/A" : percent(r.returning_share)) },
                ]}
              />
            )
          }
        >
          <Result query={backers} label="backers" height={310} isEmpty={(d) => d.length === 0}>
            {(data) => (
              <MonthlyColumns
                summary="New and returning backers by launch month. Use the Table button for the values."
                unit="count"
                series={BACKERS}
                height={280}
                data={data.map((p) => ({ label: asMonth(p.month), new: p.new_backers, returning: p.returning_backers, stable: p.is_stable_window }))}
              />
            )}
          </Result>
        </Panel>
        <Panel
          className="xl:col-span-2"
          title="Gift-size segments"
          note="Collected individual gifts. These are segments of gifts, not of people."
          table={
            segments.data && (
              <DataTable
                caption="Gift-size segments"
                rows={segments.data}
                columns={[
                  { head: "Gift size", cell: (r) => r.gift_band },
                  { head: "Gifts", num: true, cell: (r) => count(r.gifts) },
                  { head: "Money", num: true, cell: (r) => euro(r.amount) },
                  { head: "Gifts %", num: true, cell: (r) => percent(r.share_of_gifts) },
                  { head: "Money %", num: true, cell: (r) => percent(r.share_of_amount) },
                ]}
              />
            )
          }
        >
          <Result query={segments} label="segments" height={300} isEmpty={(d) => d.every((s) => s.gifts === 0)}>
            {(data) => (
              <>
                <Legend series={[...SHARES]} />
                <ul className="space-y-4 text-sm">
                  {data.map((band) => (
                    <li key={band.gift_band}>
                      <p className="mb-1">{band.gift_band}</p>
                      {SHARES.map((s) => (
                        <div key={s.key} className="mb-0.5 flex items-center gap-2" title={`${s.name}: ${percent(band[s.key])}`}>
                          <div className="h-3 min-w-px rounded-r" style={{ width: `${band[s.key] * 85}%`, background: s.color }} />
                          <span className="figures text-xs font-semibold">{percent(band[s.key])}</span>
                        </div>
                      ))}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </Result>
        </Panel>
        <Panel
          className="xl:col-span-3"
          title="How quickly money arrives, by launch quarter"
          note="Share of each cohort’s collected money that had arrived by the end of each week. These are campaign cohorts, and the filters above do not change them."
        >
          <Result query={cohorts} label="cohorts" height={300} isEmpty={(d) => d.length === 0}>
            {(data) => <CohortGrid cells={data} />}
          </Result>
        </Panel>
      </div>
    </>
  );
}
