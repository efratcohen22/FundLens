import type { Unit } from "./types";

const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export const count = (value: number) => whole.format(value);
export const euro = (value: number) => `€${whole.format(value)}`;
export const percent = (value: number) => `${decimal.format(value * 100)}%`;

/** Short form for axes only. Tooltips and tables show the exact figure. */
export function short(value: number, unit: Unit): string {
  const prefix = unit.startsWith("eur") ? "€" : "";
  if (unit === "percent") return `${whole.format(value * 100)}%`;
  if (Math.abs(value) >= 1_000_000) return `${prefix}${+(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `${prefix}${+(value / 1_000).toFixed(1)}k`;
  return `${prefix}${+value.toFixed(1)}`;
}

export function byUnit(value: number | null | undefined, unit: Unit): string {
  if (value === null || value === undefined) return "N/A";
  switch (unit) {
    case "eur":
      return euro(value);
    case "eur2":
      return `€${value.toFixed(2)}`;
    case "percent":
      return percent(value);
    case "count":
      return count(value);
    case "number":
      return value.toFixed(2);
  }
}

// API dates are plain days. UTC keeps them from sliding to the day before.
const utc = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-US", { timeZone: "UTC", ...options });
const day = utc({ day: "numeric", month: "short", year: "numeric" });
const month = utc({ month: "short", year: "numeric" });
export const asDay = (iso: string) => day.format(new Date(iso));
export const asMonth = (iso: string) => month.format(new Date(iso));
export const asQuarter = (iso: string) => `${iso.slice(0, 4)} Q${Math.ceil(Number(iso.slice(5, 7)) / 3)}`;
