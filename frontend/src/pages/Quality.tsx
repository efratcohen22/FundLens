import { CircleAlert, CircleCheck, Info, TriangleAlert } from "lucide-react";

import { DataTable, PageTitle, Panel } from "../components/Panel";
import { Result } from "../components/states";
import { useApi } from "../lib/api";
import { asDay, count, euro, percent } from "../lib/format";
import type { DataQuality, EtlStatus } from "../lib/types";

const SEVERITY = {
  error: { icon: CircleAlert, name: "Error", color: "text-alarm" },
  warning: { icon: TriangleAlert, name: "Warning", color: "text-ochre-deep" },
  info: { icon: Info, name: "Note", color: "text-slate" },
};

const number = (value: number) => (Number.isInteger(value) ? count(value) : value.toLocaleString("en-US", { maximumFractionDigits: 2 }));

export default function Quality() {
  const quality = useApi<DataQuality>("/data-quality");
  const etl = useApi<EtlStatus>("/etl/status");
  return (
    <>
      <PageTitle title="Data quality">
        Every load is checked against the source files and the published paper. Rows that fail are set aside and counted, never silently dropped.
      </PageTitle>
      <Result query={quality} label="data quality" height={400}>
        {(data) => {
          const run = data.last_run;
          const passed = data.reconciliation.filter((c) => c.passed).length;
          return (
            <div className="space-y-6">
              <dl className="grid grid-cols-2 border-t border-b border-line md:grid-cols-4">
                {[
                  ["Rows in the source", run ? count(run.rows_extracted ?? 0) : "N/A"],
                  ["Loaded", run ? count(run.rows_loaded ?? 0) : "N/A"],
                  ["Set aside", run ? count(run.rows_quarantined ?? 0) : "N/A"],
                  ["Reconciliation checks passed", `${passed} of ${data.reconciliation.length}`],
                ].map(([name, value]) => (
                  <div key={name} className="px-4 py-4">
                    <dt className="text-sm text-slate">{name}</dt>
                    <dd className="font-display text-3xl font-bold tracking-tight">{value}</dd>
                  </div>
                ))}
              </dl>
              <Panel title="Findings" note="What was found in the source and what the pipeline did about it.">
                <DataTable
                  full
                  caption="Data quality findings"
                  rows={data.issues}
                  columns={[
                    {
                      head: "Level",
                      cell: (r) => {
                        const { icon: Icon, name, color } = SEVERITY[r.severity];
                        return (
                          <span className={`inline-flex items-center gap-1.5 font-semibold ${color}`}>
                            <Icon className="size-4" aria-hidden /> {name}
                          </span>
                        );
                      },
                    },
                    { head: "Finding", cell: (r) => <span className="block max-w-[70ch] min-w-64">{r.description}</span> },
                    { head: "Action", cell: (r) => <span className="block min-w-32 first-letter:uppercase">{r.action}</span> },
                    { head: "Records", num: true, cell: (r) => count(r.record_count) },
                    { head: "Amount", num: true, cell: (r) => (r.amount_eur === null ? "" : euro(r.amount_eur)) },
                  ]}
                />
              </Panel>
              <Panel title="Reconciliation" note="Warehouse totals compared with the raw files and the figures printed in the paper.">
                <DataTable
                  full
                  caption="Reconciliation checks"
                  rows={data.reconciliation}
                  columns={[
                    {
                      head: "Result",
                      cell: (r) => (
                        <span className={`inline-flex items-center gap-1.5 font-semibold ${r.passed ? "text-teal-deep" : "text-alarm"}`}>
                          {r.passed ? <CircleCheck className="size-4" aria-hidden /> : <CircleAlert className="size-4" aria-hidden />}
                          {r.passed ? "Passed" : "Failed"}
                        </span>
                      ),
                    },
                    { head: "Check", cell: (r) => <span className="block min-w-64">{r.check_name}</span> },
                    { head: "Expected", num: true, cell: (r) => number(r.expected) },
                    { head: "Actual", num: true, cell: (r) => number(r.actual) },
                  ]}
                />
              </Panel>
              <div className="grid items-start gap-6 xl:grid-cols-2">
                <Panel title="Least complete columns" note="Missing values per source column, worst first.">
                  <DataTable
                    caption="Column completeness"
                    rows={data.columns}
                    columns={[
                      { head: "Column", cell: (r) => `${r.column_name} (${r.source_table})` },
                      { head: "Missing", num: true, cell: (r) => count(r.missing_count) },
                      { head: "Complete", num: true, cell: (r) => percent(r.completeness) },
                    ]}
                  />
                </Panel>
                <Panel title="Pipeline runs" note="A run is skipped when the source files have not changed.">
                  <Result query={etl} label="pipeline runs">
                    {(status) => (
                      <DataTable
                        caption="Pipeline runs"
                        rows={status.runs}
                        columns={[
                          { head: "Run", cell: (r) => r.run_id },
                          { head: "Date", cell: (r) => asDay(r.started_at) },
                          { head: "Status", cell: (r) => r.status },
                          { head: "Loaded", num: true, cell: (r) => (r.rows_loaded === null ? "" : count(r.rows_loaded)) },
                          { head: "Seconds", num: true, cell: (r) => r.duration_seconds?.toFixed(1) ?? "" },
                        ]}
                      />
                    )}
                  </Result>
                </Panel>
              </div>
            </div>
          );
        }}
      </Result>
    </>
  );
}
