import { useNavigate } from "react-router-dom";

import { COLORS, MonthlyColumns, RankedBars } from "../components/charts";
import { Figures } from "../components/Figures";
import { DataTable, PageTitle, Panel } from "../components/Panel";
import { Result } from "../components/states";
import { useApi } from "../lib/api";
import { useFilters } from "../lib/filters";
import { asMonth, count, euro } from "../lib/format";
import type { Breakdown, TrendPoint } from "../lib/types";

const SERIES = [
  { key: "individual", name: "Individual gifts", color: COLORS.teal },
  { key: "matched", name: "Institutional matching", color: COLORS.blue },
];

export function useBreakdown(metrics: string[], dimension: string, limit = 20) {
  const { query } = useFilters();
  const search = new URLSearchParams(query);
  for (const metric of metrics) search.append("metric", metric);
  search.set("dimension", dimension);
  search.set("limit", String(limit));
  return useApi<Breakdown>("/breakdown", search.toString());
}

export default function Executive() {
  const { query, set } = useFilters();
  const trend = useApi<TrendPoint[]>("/funding/trend", query);
  const categories = useBreakdown(["total_collected_funding"], "category");
  const campaigns = useBreakdown(["total_collected_funding", "total_donations"], "campaign", 8);
  const navigate = useNavigate();

  return (
    <>
      <PageTitle title="Executive dashboard">
        What Goteo campaigns raised, how often they succeeded, and how well the data backs each figure. Open a figure to see its definition.
      </PageTitle>
      <Figures page="executive" />
      <div className="grid gap-6 xl:grid-cols-3">
        <Panel
          className="xl:col-span-3"
          title="Collected funding by month"
          note="Faded months are incomplete in the published dataset, so they should not be compared with the others."
          table={
            trend.data && (
              <DataTable
                caption="Collected funding by month"
                rows={trend.data}
                columns={[
                  { head: "Month", cell: (r) => asMonth(r.month) + (r.is_stable_window ? "" : " (incomplete)") },
                  { head: "Individual gifts", num: true, cell: (r) => euro(r.individual) },
                  { head: "Matching", num: true, cell: (r) => euro(r.matched) },
                  { head: "Collected", num: true, cell: (r) => euro(r.collected) },
                  { head: "Gifts", num: true, cell: (r) => count(r.donations) },
                ]}
              />
            )
          }
        >
          <Result query={trend} label="monthly funding" height={330} isEmpty={(d) => d.length === 0}>
            {(data) => (
              <MonthlyColumns
                summary={`Collected funding for ${data.length} months. Use the Table button for the values.`}
                unit="eur"
                series={SERIES}
                data={data.map((p) => ({ label: asMonth(p.month), individual: p.individual, matched: p.matched, stable: p.is_stable_window }))}
              />
            )}
          </Result>
        </Panel>
        <Panel title="Funding by category">
          <Result query={categories} label="categories" height={420} isEmpty={(d) => d.rows.length === 0}>
            {(d) => (
              <RankedBars unit="eur" rows={d.rows.map((r) => ({ label: String(r.category), value: r.total_collected_funding as number }))} />
            )}
          </Result>
        </Panel>
        <Panel className="xl:col-span-2" title="Campaigns that raised the most" note="Choose a campaign to find it in the campaign list.">
          <Result query={campaigns} label="campaigns" height={420} isEmpty={(d) => d.rows.length === 0}>
            {(d) => (
              <DataTable
                caption="Campaigns that raised the most"
                rows={d.rows}
                columns={[
                  {
                    head: "Campaign",
                    cell: (r) => (
                      <button type="button" className="link text-left"
                        onClick={() => navigate(`/campaigns?search=${encodeURIComponent(String(r.campaign))}`)}>
                        {String(r.campaign)}
                      </button>
                    ),
                  },
                  { head: "Collected", num: true, cell: (r) => euro(r.total_collected_funding as number) },
                  { head: "Gifts", num: true, cell: (r) => count(r.total_donations as number) },
                ]}
              />
            )}
          </Result>
        </Panel>
      </div>
      <p className="mt-6 text-sm text-slate">
        To compare like with like,{" "}
        <button type="button" className="link" onClick={() => set({ date_from: "2018-05-01", date_to: "2019-02-28" })}>
          show the latest comparable ten months
        </button>
        . The growth rate always compares them with the same months a year earlier.
      </p>
    </>
  );
}
