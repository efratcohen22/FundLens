import { ExternalLink } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { COLORS, Lines } from "../components/charts";
import { DataTable, Panel } from "../components/Panel";
import { Result } from "../components/states";
import { useApi } from "../lib/api";
import { asDay, count, euro, percent } from "../lib/format";
import type { CampaignDetail as Detail } from "../lib/types";

export default function CampaignDetail() {
  const { key } = useParams();
  const result = useApi<Detail>(`/campaigns/${encodeURIComponent(key ?? "")}`);
  return (
    <>
      <p className="mb-4 text-sm"><Link className="link" to="/campaigns">All campaigns</Link></p>
      <Result query={result} label="campaign" height={400}>
        {({ campaign: c, daily }) => {
          let running = 0;
          const progress = daily.map((d) => {
            running += d.individual + d.matched;
            return { label: asDay(d.day), pledged: running, goal: c.min_goal };
          });
          const facts: [string, string][] = [
            ["Outcome", c.is_successful ? "Funded" : "Not funded"],
            ["Collected", euro(c.collected_amount)],
            ["Minimum goal", euro(c.min_goal)],
            ["Goal reached", percent(c.goal_achievement)],
            ["Days to goal", c.days_to_goal === null ? "Not reached" : count(c.days_to_goal)],
            ["From matching", euro(c.matched_collected)],
            ["Backers", count(c.backers)],
            ["Returning backers", c.returning_backers === null ? "Not published" : count(c.returning_backers)],
            ["Category", c.category],
            ["Funding type", c.funding_type],
            ["Run by", c.legal_type],
            ["Dates", `${asDay(c.published_date)} to ${asDay(c.finished_date)}`],
          ];
          return (
            <>
              <h1 className="text-3xl font-bold tracking-tight">{c.campaign_name}</h1>
              {c.url && (
                <p className="mt-1 text-sm">
                  <a className="link inline-flex items-center gap-1" href={c.url} target="_blank" rel="noreferrer">
                    View on Goteo.org <ExternalLink className="size-3.5" aria-hidden />
                  </a>
                </p>
              )}
              <dl className="my-6 grid grid-cols-2 gap-x-6 border-t border-line md:grid-cols-4">
                {facts.map(([name, value]) => (
                  <div key={name} className="border-b border-line py-3">
                    <dt className="text-sm text-slate">{name}</dt>
                    <dd className="figures font-semibold">{value}</dd>
                  </div>
                ))}
              </dl>
              <Panel
                title="Money pledged since launch"
                note="Pledges in total, including money that was later returned."
                table={
                  <DataTable
                    caption="Pledges by day"
                    rows={daily}
                    columns={[
                      { head: "Day", cell: (r) => asDay(r.day) },
                      { head: "Individual gifts", num: true, cell: (r) => euro(r.individual) },
                      { head: "Matching", num: true, cell: (r) => euro(r.matched) },
                    ]}
                  />
                }
              >
                {daily.length ? (
                  <Lines summary={`Pledges reached ${euro(running)} against a minimum goal of ${euro(c.min_goal)}.`} unit="eur" data={progress}
                    series={[
                      { key: "pledged", name: "Pledged so far", color: COLORS.teal },
                      { key: "goal", name: "Minimum goal", color: COLORS.ochre },
                    ]} />
                ) : (
                  <p className="text-sm text-slate">The source has no donation rows for this campaign. The amounts above come from the campaign table.</p>
                )}
              </Panel>
            </>
          );
        }}
      </Result>
    </>
  );
}
