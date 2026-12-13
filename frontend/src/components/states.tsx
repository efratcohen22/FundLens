import type { UseQueryResult } from "@tanstack/react-query";
import { CircleAlert } from "lucide-react";
import type { ReactNode } from "react";

import type { ApiError } from "../lib/api";
import { useFilters } from "../lib/filters";

export function Loading({ label, height = 160 }: { label: string; height?: number }) {
  return (
    <div role="status" className="flex items-center justify-center text-sm text-slate" style={{ minHeight: height }}>
      Loading {label}…
    </div>
  );
}

export function Failure({ error, retry }: { error: ApiError; retry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded bg-alarm-wash p-4 text-sm">
      <CircleAlert className="mt-0.5 size-4 shrink-0 text-alarm" aria-hidden />
      <div>
        <p>{error.message}</p>
        {retry && (
          <button type="button" className="button mt-3" onClick={retry}>
            Try again
          </button>
        )}
      </div>
    </div>
  );
}

export function Empty({ children }: { children?: ReactNode }) {
  const { isFiltered, reset } = useFilters();
  return (
    <div className="flex min-h-40 flex-col items-center justify-center gap-3 text-center text-sm text-slate">
      <p>{children ?? "Nothing in the data matches these filters."}</p>
      {isFiltered && (
        <button type="button" className="button" onClick={reset}>
          Reset filters
        </button>
      )}
    </div>
  );
}

/** One place decides between loading, failed, empty and ready, so no page can forget a state. */
export function Result<T>({
  query,
  label,
  height,
  isEmpty,
  children,
}: {
  query: UseQueryResult<T, ApiError>;
  label: string;
  height?: number;
  isEmpty?: (data: T) => boolean;
  children: (data: T) => ReactNode;
}) {
  if (query.isPending) return <Loading label={label} height={height} />;
  if (query.isError) return <Failure error={query.error} retry={() => void query.refetch()} />;
  if (isEmpty?.(query.data)) return <Empty />;
  return <>{children(query.data)}</>;
}
