import { Table2, ChartNoAxesColumn } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

export interface Column<Row> {
  head: string;
  cell: (row: Row) => ReactNode;
  num?: boolean;
}

/** Long tables scroll inside the panel. `full` shows every row, for lists a reader must not miss the end of. */
export function DataTable<Row>({ rows, columns, caption, full = false }: {
  rows: Row[];
  columns: Column<Row>[];
  caption: string;
  full?: boolean;
}) {
  return (
    <div className={`overflow-auto ${full ? "" : "max-h-105"}`} tabIndex={0} role="region" aria-label={caption}>
      <table className="data-table">
        <caption className="sr-only">{caption}</caption>
        <thead className="sticky top-0 bg-paper">
          <tr>
            {columns.map((c) => (
              <th key={c.head} scope="col" className={c.num ? "num" : ""}>
                {c.head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((c) => (
                <td key={c.head} className={c.num ? "num" : ""}>
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Surface for one chart or table. `table` adds a switch to the same numbers as text. */
export function Panel({
  title,
  note,
  table,
  className = "",
  children,
}: {
  title: string;
  note?: ReactNode;
  table?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  const id = useId();
  const Icon = asTable ? ChartNoAxesColumn : Table2;
  return (
    <section aria-labelledby={id} className={`min-w-0 rounded-md border border-line bg-paper p-5 ${className}`}>
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <h2 id={id} className="text-lg leading-snug font-bold">
            {title}
          </h2>
          {note && <p className="mt-1 max-w-[70ch] text-sm text-slate">{note}</p>}
        </div>
        {table && (
          <button type="button" className="button shrink-0" aria-pressed={asTable} onClick={() => setAsTable(!asTable)}>
            <Icon className="size-4" aria-hidden />
            {asTable ? "Chart" : "Table"}
          </button>
        )}
      </div>
      {asTable ? table : children}
    </section>
  );
}

export function PageTitle({ title, children }: { title: string; children: ReactNode }) {
  return (
    <header className="mb-6">
      <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      <p className="mt-1 max-w-[75ch] text-slate">{children}</p>
    </header>
  );
}
