import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";

import { EvidenceMark } from "../components/Evidence";
import { PageTitle } from "../components/Panel";
import { Result } from "../components/states";
import { useApi } from "../lib/api";
import type { MetricDefinition, Status } from "../lib/types";

function Entry({ metric, open }: { metric: MetricDefinition; open: boolean }) {
  const facts: [string, string | null][] = [
    ["Formula", metric.status === "unsupported" ? null : metric.formula],
    ["Why it is missing", metric.reason],
    ["Use instead", metric.alternatives.join(", ") || null],
    ["Counts only", metric.filters],
    ["Leaves out", metric.exclusions],
    ["Denominator", metric.denominator],
    ["Time grain", metric.time_grain],
    ["Missing values", metric.null_handling],
    ["Zero", metric.zero_handling],
    ["Limits", metric.limitations],
  ];
  return (
    <details id={metric.id} open={open} className="scroll-mt-6 border-b border-line py-3">
      <summary className="grid list-none gap-x-6 gap-y-1 md:grid-cols-[16rem_minmax(0,1fr)_9rem] [&::-webkit-details-marker]:hidden">
        <span className="font-semibold">{metric.name}</span>
        <span className="text-sm text-slate">{metric.definition}</span>
        <EvidenceMark status={metric.status} />
      </summary>
      <div className="mt-4 mb-3 space-y-4 md:ml-70">
        <dl className="grid gap-x-6 gap-y-2 text-sm md:grid-cols-[9rem_minmax(0,1fr)]">
          {facts.map(([name, value]) => value && value !== "none" && (
            <div key={name} className="contents">
              <dt className="text-slate">{name}</dt>
              <dd className="max-w-[70ch]">{value}</dd>
            </div>
          ))}
        </dl>
        {([["SQL", metric.sql], ["DAX", metric.dax]] as const).map(([name, code]) => code && (
          <div key={name}>
            <p className="mb-1 text-sm text-slate">{name}</p>
            <pre className="overflow-x-auto rounded bg-ink whitespace-pre-wrap p-3 text-xs leading-relaxed text-white" tabIndex={0}>{code}</pre>
          </div>
        ))}
      </div>
    </details>
  );
}

export default function Glossary() {
  const metrics = useApi<MetricDefinition[]>("/metrics");
  const { hash } = useLocation();
  const target = hash.slice(1);
  const [term, setTerm] = useState("");
  const [status, setStatus] = useState<Status | "">("");

  useEffect(() => {
    if (metrics.data && target) document.getElementById(target)?.scrollIntoView();
  }, [metrics.data, target]);

  return (
    <>
      <PageTitle title="Metric glossary">
        One definition per metric, shared by this site, the API, the assistant and the Power BI report.
      </PageTitle>
      <div className="mb-4 flex flex-wrap gap-3">
        <label className="relative">
          <span className="sr-only">Search metrics</span>
          <Search className="absolute top-2.5 left-2.5 size-4 text-slate" aria-hidden />
          <input type="search" className="field w-72 pl-8!" placeholder="Name, definition or synonym" value={term} onChange={(e) => setTerm(e.target.value)} />
        </label>
        <select className="field" aria-label="Evidence" value={status} onChange={(e) => setStatus(e.target.value as Status | "")}>
          <option value="">Any evidence</option>
          <option value="supported">Supported</option>
          <option value="proxy">Proxy</option>
          <option value="unsupported">Not in the data</option>
        </select>
      </div>
      <Result query={metrics} label="metrics" height={400}>
        {(all) => {
          const words = term.toLowerCase().split(/\s+/).filter(Boolean);
          const found = all.filter((m) => {
            const text = [m.name, m.definition, ...m.synonyms].join(" ").toLowerCase();
            return (!status || m.status === status) && words.every((w) => text.includes(w));
          });
          const groups = [...new Set(found.map((m) => m.group))];
          return (
            <>
              <p className="text-sm text-slate" aria-live="polite">{found.length} of {all.length} metrics</p>
              {found.length === 0 && <p className="py-10">No metric matches. Try a shorter word, such as “gift” or “match”.</p>}
              {groups.map((group) => (
                <section key={group} className="mt-8">
                  <h2 className="border-b border-ink pb-2 text-lg font-bold">{group}</h2>
                  {found.filter((m) => m.group === group).map((m) => (
                    <Entry key={m.id} metric={m} open={m.id === target} />
                  ))}
                </section>
              ))}
            </>
          );
        }}
      </Result>
    </>
  );
}
