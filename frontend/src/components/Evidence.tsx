import type { Status } from "../lib/types";

const STATUS = {
  supported: { label: "Supported", text: "text-teal-deep", help: "Calculated directly from the source data" },
  proxy: { label: "Proxy", text: "text-ochre-deep", help: "A stand-in for what cannot be measured here" },
  unsupported: { label: "Not in the data", text: "text-slate", help: "The source cannot support this metric" },
} as const;

/**
 * The one recurring mark of the product: how well the data backs a figure.
 * Full, half and empty circle differ in shape, so colour is never the only signal.
 */
export function EvidenceMark({ status, label = true }: { status: Status; label?: boolean }) {
  const { label: name, text, help } = STATUS[status];
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${text}`} title={help}>
      <svg viewBox="0 0 12 12" className="size-3 shrink-0" aria-hidden>
        <circle cx="6" cy="6" r="5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeDasharray={status === "unsupported" ? "2.2 1.7" : undefined} />
        {status === "supported" && <circle cx="6" cy="6" r="5" fill="currentColor" />}
        {status === "proxy" && <path d="M6 1a5 5 0 0 1 0 10z" fill="currentColor" />}
      </svg>
      <span className={label ? "" : "sr-only"}>{name}</span>
    </span>
  );
}
