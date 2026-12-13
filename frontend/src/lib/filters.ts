import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";

const KEYS = ["date_from", "date_to", "funding_type", "category"] as const;
export type FilterKey = (typeof KEYS)[number];

/**
 * Filters live in the address bar, so a filtered view can be bookmarked or shared
 * and the back button undoes a filter.
 */
export function useFilters() {
  const [params, setParams] = useSearchParams();
  return useMemo(() => {
    const active = new URLSearchParams();
    for (const key of KEYS) {
      const value = params.get(key);
      if (value) active.set(key, value);
    }
    return {
      /** Query string with the filters only, ready for the API and for links between pages. */
      query: active.toString(),
      values: Object.fromEntries(KEYS.map((k) => [k, params.get(k) ?? ""])) as Record<FilterKey, string>,
      isFiltered: active.size > 0,
      hasDates: active.has("date_from") || active.has("date_to"),
      set: (changes: Partial<Record<FilterKey, string>>) =>
        setParams((current) => {
          const next = new URLSearchParams(current);
          for (const [key, value] of Object.entries(changes)) {
            if (value) next.set(key, value);
            else next.delete(key);
          }
          next.delete("page");
          return next;
        }),
      reset: () =>
        setParams((current) => {
          const next = new URLSearchParams(current);
          for (const key of [...KEYS, "page"]) next.delete(key);
          return next;
        }),
    };
  }, [params, setParams]);
}
