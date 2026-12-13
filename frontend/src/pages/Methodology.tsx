import type { ReactNode } from "react";

import { DataTable, PageTitle, Panel } from "../components/Panel";
import { Result } from "../components/states";
import { useApi } from "../lib/api";
import { asMonth, count } from "../lib/format";
import type { DataQuality, EtlStatus, FilterOptions, SourceInfo } from "../lib/types";

function Section({ id, title, children }: { id?: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-6">
      <h2 className="mb-2 text-xl font-bold">{title}</h2>
      <div className="max-w-[72ch] space-y-3">{children}</div>
    </section>
  );
}

export default function Methodology() {
  const source = useApi<SourceInfo>("/sources");
  const range = useApi<FilterOptions>("/filters").data;
  const run = useApi<EtlStatus>("/etl/status").data?.last_success;
  const issues = useApi<DataQuality>("/data-quality").data?.issues;
  const records = (rule: string) => {
    const issue = issues?.find((i) => i.rule_code === rule);
    return issue ? count(issue.record_count) : "…";
  };
  return (
    <>
      <PageTitle title="Sources and methodology">Where the numbers come from, how they were prepared and what they cannot tell you.</PageTitle>
      <div className="space-y-10">
        <Result query={source} label="source">
          {(s) => (
            <Panel title={s.title} note={`Version ${s.version}, license ${s.license}. Amounts are in euros.`}>
              <p className="mb-4 flex flex-wrap gap-x-6 gap-y-1 text-sm">
                <a className="link" href={s.doi} target="_blank" rel="noreferrer">Dataset on Harvard Dataverse</a>
                <a className="link" href={s.url} target="_blank" rel="noreferrer">Paper in Scientific Data</a>
              </p>
              <DataTable
                caption="Source files"
                rows={s.files}
                columns={[
                  { head: "File", cell: (f) => f.name },
                  { head: "Size", num: true, cell: (f) => `${count(f.bytes / 1024)} KB` },
                  { head: "SHA-256 (first 16)", cell: (f) => <code className="text-xs">{f.sha256.slice(0, 16)}</code> },
                ]}
              />
            </Panel>
          )}
        </Result>
        <Section title="From file to figure">
          <p>
            The pipeline checks the files against their published checksums, applies the cleaning rules and loads a star schema in PostgreSQL.
            {run && ` The last load read ${count(run.rows_extracted ?? 0)} donation rows, kept ${count(run.rows_loaded ?? 0)} and set ${count(run.rows_quarantined ?? 0)} aside because their campaign is missing from the campaign table.`}
          </p>
          <p>Each metric is defined once in a catalog. The SQL behind this site and the DAX in the Power BI report are generated from it. Automated tests compare the SQL with an independent calculation on the raw files, and a separate check compares the DAX with the SQL.</p>
        </Section>
        <Section id="donor-identity" title="Why there is no donor retention">
          <p>
            Retention needs an ID that stays the same when a person gives again. The file has a column that looks like one. From row to row it only ever stays the same or
            rises by exactly one, across all {records("DONOR_ID_NOT_PERSISTENT")} identified gifts. It numbers runs of neighboring rows, so a person who gives again
            later receives a new number.
          </p>
          <p>Publishing a retention rate from it would produce a precise, wrong number. The test runs on every load, so an extract with real donor IDs would be recognized.</p>
        </Section>
        <Section title="Which months can be compared">
          <p>
            {range ? `${asMonth(range.stable_start)} to ${asMonth(range.stable_end)}.` : "…"} Before that, campaigns that started earlier are missing. After it, many
            campaigns are missing from the campaign table. Growth compares the same ten months in two consecutive years.
          </p>
        </Section>
        <Section title="What the figures do not show">
          <ul className="list-disc space-y-2 pl-5">
            <li>Cause and effect. Match-funded campaigns were chosen by institutions, so a higher success rate can reflect the choice.</li>
            <li>Duration as a success factor. Goteo gives a second round only to campaigns that reached their minimum, so a long campaign is a result of success.</li>
            <li>Marketing. The source has no costs, visits or emails, so ROI, conversion and acquisition cost cannot be calculated.</li>
            <li>All matching money. Some top-ups are not flagged in the source, so the matching share is a lower bound.</li>
            <li>Today. This is a published research dataset, not a live feed.</li>
          </ul>
        </Section>
        <Section title="Privacy">
          <p>Donors appear in the source only as a code. Their free-text messages could contain personal details, so they are not loaded. The assistant sends only aggregated results to a language model, never single gifts.</p>
        </Section>
      </div>
    </>
  );
}
