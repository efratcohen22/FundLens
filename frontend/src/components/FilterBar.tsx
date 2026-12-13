import { RotateCcw } from "lucide-react";

import { useApi } from "../lib/api";
import { useFilters } from "../lib/filters";
import type { FilterOptions } from "../lib/types";

/** Filters of the three analysis pages. They are stored in the address bar. */
export function FilterBar() {
  const options = useApi<FilterOptions>("/filters").data;
  const { values, set, reset, isFiltered } = useFilters();
  const inverted = Boolean(values.date_from && values.date_to && values.date_from > values.date_to);

  const date = (key: "date_from" | "date_to", label: string) => (
    <label className="flex items-center gap-2">
      <span className="text-slate">{label}</span>
      <input type="date" className="field" value={values[key]} min={options?.date_min} max={options?.date_max}
        aria-invalid={inverted} onChange={(e) => set({ [key]: e.target.value })} />
    </label>
  );
  const choice = (key: "funding_type" | "category", all: string, items: string[] = []) => (
    <select className="field max-w-52" aria-label={all.replace("All ", "Filter by ")} value={values[key]} onChange={(e) => set({ [key]: e.target.value })}>
      <option value="">{all}</option>
      {items.map((item) => (
        <option key={item}>{item}</option>
      ))}
    </select>
  );

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
      {date("date_from", "From")}
      {date("date_to", "to")}
      {options && (
        <button type="button" className="button" title="May 2017 to February 2019. Months outside it are incomplete."
          onClick={() => set({ date_from: options.stable_start, date_to: options.stable_end })}>
          Complete months only
        </button>
      )}
      {choice("funding_type", "All funding types", options?.funding_types)}
      {choice("category", "All categories", options?.categories)}
      <button type="button" className="button" disabled={!isFiltered} onClick={reset}>
        <RotateCcw className="size-4" aria-hidden />
        Reset
      </button>
      {inverted && (
        <p role="alert" className="text-alarm">
          The start date is after the end date.
        </p>
      )}
    </div>
  );
}
