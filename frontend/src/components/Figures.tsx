import { Link } from "react-router-dom";

import { useApi } from "../lib/api";
import { useFilters } from "../lib/filters";
import type { MetricValue } from "../lib/types";
import { EvidenceMark } from "./Evidence";
import { Result } from "./states";

function Figure({ metric, lead, dated }: { metric: MetricValue; lead: boolean; dated: boolean }) {
  const missing = metric.status === "unsupported";
  return (
    <details className="group h-full border-b border-line px-4 py-3 open:bg-paper [&:not([open])]:hover:bg-paper/70">
      <summary className="list-none [&::-webkit-details-marker]:hidden">
        <span className="block text-sm text-slate">{metric.name}</span>
        <span
          className={`my-0.5 block font-display font-bold tracking-tight ${lead ? "text-3xl" : "text-2xl"} ${missing ? "text-slate" : ""}`}
        >
          {metric.formatted}
        </span>
        <EvidenceMark status={metric.status} />
      </summary>
      <div className="mt-3 space-y-2 text-sm">
        <p>{metric.definition}</p>
        {metric.reason && <p>{metric.reason}</p>}
        <p className="text-slate">{metric.limitations}</p>
        {dated && metric.ignores_date_filter && <p className="text-ochre-deep">The date filter does not change this figure.</p>}
        <Link className="link" to={`/glossary#${metric.id}`}>
          Formula and SQL
        </Link>
      </div>
    </details>
  );
}

/** Headline figures of a page. Opening one shows its definition, limits and evidence. */
export function Figures({ page }: { page: "executive" | "donors" | "campaigns" }) {
  const { query, hasDates } = useFilters();
  const result = useApi<MetricValue[]>(`/kpis/${page}`, query);
  return (
    <section aria-label="Key figures" className="mb-8 overflow-hidden border-y border-line">
      <Result query={result} label="figures" height={260}>
        {(metrics) => (
          <div className="-mb-px grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
            {metrics.map((metric, i) => (
              <div key={metric.id} className={i === 0 ? "col-span-2 md:col-span-1" : ""}>
                <Figure metric={metric} lead={i === 0} dated={hasDates} />
              </div>
            ))}
          </div>
        )}
      </Result>
    </section>
  );
}
