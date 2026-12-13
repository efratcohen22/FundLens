import { ArrowDown, ArrowUp, Search } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { COLORS, RankedBars } from "../components/charts";
import { Figures } from "../components/Figures";
import { PageTitle, Panel } from "../components/Panel";
import { Result } from "../components/states";
import { useApi } from "../lib/api";
import { useFilters } from "../lib/filters";
import { asDay, count, euro, percent } from "../lib/format";
import type { CampaignPage } from "../lib/types";
import { useBreakdown } from "./Executive";

const SIZE = 15;
const COLUMNS = [
  { key: "campaign_name", head: "Campaign" },
  { key: "published_date", head: "Launched" },
  { key: "min_goal", head: "Minimum goal", num: true },
  { key: "collected_amount", head: "Collected", num: true },
  { key: "goal_achievement", head: "Goal reached", num: true },
  { key: "backers", head: "Backers", num: true },
] as const;

function CampaignTable() {
  const { query: filters } = useFilters();
  const [params, setParams] = useSearchParams();
  const page = Math.max(1, Number(params.get("page")) || 1);
  const sort = params.get("sort") ?? "collected_amount";
  const direction = params.get("direction") ?? "desc";
  const outcome = params.get("successful") ?? "";
  const search = params.get("search") ?? "";
  const [draft, setDraft] = useState(search);

  const change = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries({ page: "", ...changes })) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next, { preventScrollReset: true });
  };

  const request = new URLSearchParams(filters);
  request.set("page", String(page));
  request.set("page_size", String(SIZE));
  request.set("sort", sort);
  request.set("direction", direction);
  if (search) request.set("search", search);
  if (outcome) request.set("successful", outcome);
  const result = useApi<CampaignPage>("/campaigns", request.toString());

  const submit = (event: FormEvent) => {
    event.preventDefault();
    change({ search: draft.trim() });
  };

  return (
    <Panel className="mt-6" title="All campaigns" note="The date filter applies to the launch date. Open a campaign to see its daily progress.">
      <form onSubmit={submit} className="mb-4 flex flex-wrap gap-2">
        <input type="search" className="field w-64" placeholder="Campaign name" aria-label="Campaign name" maxLength={100}
          value={draft} onChange={(e) => setDraft(e.target.value)} />
        <button type="submit" className="button">
          <Search className="size-4" aria-hidden />
          Search
        </button>
        <select className="field" aria-label="Outcome" value={outcome} onChange={(e) => change({ successful: e.target.value })}>
          <option value="">Any outcome</option>
          <option value="true">Funded</option>
          <option value="false">Not funded</option>
        </select>
      </form>
      <Result query={result} label="campaigns" height={520} isEmpty={(d) => d.total === 0}>
        {(data) => (
          <>
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Campaign list">
              <table className="data-table min-w-[52rem]">
                <thead>
                  <tr>
                    {COLUMNS.map((c) => {
                      const active = c.key === sort;
                      const Icon = direction === "asc" ? ArrowUp : ArrowDown;
                      return (
                        <th key={c.key} scope="col" className={"num" in c ? "num" : ""}
                          aria-sort={active ? (direction === "asc" ? "ascending" : "descending") : undefined}>
                          <button type="button" className="inline-flex items-center gap-1 hover:text-ink"
                            onClick={() => change({ sort: c.key, direction: active && direction === "desc" ? "asc" : "desc" })}>
                            {c.head}
                            {active && <Icon className="size-3.5" aria-hidden />}
                          </button>
                        </th>
                      );
                    })}
                    <th scope="col" className="pl-4!">Outcome</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((c) => (
                    <tr key={c.campaign_key}>
                      <td className="max-w-80">
                        <Link className="link" to={`/campaigns/${c.campaign_key}`}>{c.campaign_name}</Link>
                        <span className="block text-xs text-slate">{c.category}, {c.funding_type.toLowerCase()}</span>
                      </td>
                      <td className="whitespace-nowrap">{asDay(c.published_date)}</td>
                      <td className="num">{euro(c.min_goal)}</td>
                      <td className="num">{euro(c.collected_amount)}</td>
                      <td className="num">{percent(c.goal_achievement)}</td>
                      <td className="num">{count(c.backers)}</td>
                      <td className="pl-4! whitespace-nowrap">{c.is_successful ? "Funded" : "Not funded"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between gap-4 text-sm">
              <p className="text-slate" aria-live="polite">
                {count((page - 1) * SIZE + 1)} to {count(Math.min(page * SIZE, data.total))} of {count(data.total)} campaigns
              </p>
              <div className="flex gap-2">
                <button type="button" className="button" disabled={page === 1} onClick={() => change({ page: String(page - 1) })}>Previous</button>
                <button type="button" className="button" disabled={page * SIZE >= data.total} onClick={() => change({ page: String(page + 1) })}>Next</button>
              </div>
            </div>
          </>
        )}
      </Result>
    </Panel>
  );
}

export default function Campaigns() {
  const byType = useBreakdown(["campaign_success_rate", "campaigns_launched"], "funding_type");
  const byCategory = useBreakdown(["campaign_success_rate", "campaigns_launched"], "category");
  const [params] = useSearchParams();
  const rows = (d: { rows: Record<string, string | number | null>[] }, key: string) =>
    d.rows.map((r) => ({
      label: String(r[key]),
      value: r.campaign_success_rate as number | null,
      note: `${count(r.campaigns_launched as number)} ${r.campaigns_launched === 1 ? "campaign" : "campaigns"}`,
      weak: (r.campaigns_launched as number) < 30,
    }));

  return (
    <>
      <PageTitle title="Campaign analytics">
        Goteo pays out only when a campaign reaches its minimum goal within 40 days. This page shows which campaigns get there.
      </PageTitle>
      <Figures page="campaigns" />
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <Panel title="Success rate by funding type" note="Match-funded campaigns are selected by the matching institutions, so the gap is not proof that matching causes success. Faded bars have fewer than 30 campaigns.">
          <Result query={byType} label="funding types" height={180} isEmpty={(d) => d.rows.length === 0}>
            {(d) => <RankedBars unit="percent" max={1} color={COLORS.blue} rows={rows(d, "funding_type")} />}
          </Result>
        </Panel>
        <Panel title="Success rate by category" note="Faded bars have fewer than 30 campaigns, where one result moves the rate a lot.">
          <Result query={byCategory} label="categories" height={420} isEmpty={(d) => d.rows.length === 0}>
            {(d) => <RankedBars unit="percent" max={1} rows={rows(d, "category")} />}
          </Result>
        </Panel>
      </div>
      {/* A new search from another page must refill the search box. */}
      <CampaignTable key={params.get("search") ?? ""} />
    </>
  );
}
