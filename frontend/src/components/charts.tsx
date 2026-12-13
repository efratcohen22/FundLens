import type { ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { byUnit, short } from "../lib/format";
import type { Unit } from "../lib/types";

export const COLORS = { teal: "#008E7F", blue: "#3F63B5", ochre: "#C77F12" };
const AXIS = { fontSize: 12, fill: "#5B6B82" };
const GRID = "#E6EBF0";

export interface Series {
  key: string;
  name: string;
  color: string;
}

type Datum = Record<string, string | number | boolean | null>;

function Tip({ active, payload, label, series, unit, extra }: {
  active?: boolean;
  payload?: readonly { payload?: Datum }[];
  label?: string | number;
  series: Series[];
  unit: Unit;
  extra?: (row: Datum) => ReactNode;
}) {
  const row = payload?.[0]?.payload;
  if (!active || !row) return null;
  return (
    <div className="max-w-72 rounded border border-line bg-paper px-3 py-2 text-sm shadow-md">
      <p className="mb-1 font-semibold">{label}</p>
      {series.map((s) => (
        <p key={s.key} className="flex items-center gap-2">
          <span className="size-2.5 rounded-xs" style={{ background: s.color }} aria-hidden />
          <span className="text-slate">{s.name}</span>
          <span className="figures ml-auto pl-3 font-semibold">{byUnit(row[s.key] as number | null, unit)}</span>
        </p>
      ))}
      {extra?.(row)}
    </div>
  );
}

export function Legend({ series }: { series: Series[] }) {
  if (series.length < 2) return null;
  return (
    <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
      {series.map((s) => (
        <li key={s.key} className="flex items-center gap-2">
          <span className="size-3 rounded-xs" style={{ background: s.color }} aria-hidden />
          {s.name}
        </li>
      ))}
    </ul>
  );
}

/** Stacked monthly columns. Incomplete months are faded, because they must not be compared. */
export function MonthlyColumns({ data, series, unit, height = 300, summary }: {
  data: Datum[];
  series: Series[];
  unit: Unit;
  height?: number;
  summary: string;
}) {
  return (
    <figure aria-label={summary} className="m-0">
      <Legend series={series} />
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 0 }} barCategoryGap="18%">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: "#B9C4D0" }} minTickGap={24} />
          <YAxis tick={AXIS} tickLine={false} axisLine={false} width={52} tickFormatter={(v: number) => short(v, unit)} />
          <Tooltip
            cursor={{ fill: "#14233B0D" }}
            content={(p) => (
              <Tip
                active={p.active}
                payload={p.payload as readonly { payload?: Datum }[]}
                label={p.label}
                series={series}
                unit={unit}
                extra={(row) => row.stable === false && <p className="mt-1 text-ochre-deep">Incomplete month</p>}
              />
            )}
          />
          {series.map((s, i) => (
            <Bar key={s.key} dataKey={s.key} name={s.name} stackId="a" fill={s.color} stroke="#fff" strokeWidth={1}
              radius={i === series.length - 1 ? [3, 3, 0, 0] : 0} isAnimationActive={false}>
              {data.map((d, n) => (
                <Cell key={n} fillOpacity={d.stable === false ? 0.35 : 1} />
              ))}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </figure>
  );
}

/** Ranked horizontal bars in plain HTML: labels never collide and every value is readable. */
export function RankedBars({ rows, unit, color = COLORS.teal, max }: {
  rows: { label: string; value: number | null; note?: string; weak?: boolean }[];
  unit: Unit;
  color?: string;
  max?: number;
}) {
  const top = max ?? Math.max(...rows.map((r) => r.value ?? 0), 0);
  return (
    <ul className="space-y-2.5 text-sm">
      {rows.map((row) => (
        <li key={row.label} title={row.note}>
          <div className="flex justify-between gap-4">
            <span className="truncate">{row.label}</span>
            <span className="figures shrink-0 font-semibold">
              {byUnit(row.value, unit)}
              {row.note && <span className="ml-2 font-normal text-slate">{row.note}</span>}
            </span>
          </div>
          <div className="mt-1 h-2 rounded-r bg-ground">
            <div className="h-full rounded-r" style={{ width: top ? `${((row.value ?? 0) / top) * 100}%` : 0, background: color, opacity: row.weak ? 0.35 : 1 }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function Lines({ data, series, unit, height = 280, summary, domain }: {
  data: Datum[];
  series: Series[];
  unit: Unit;
  height?: number;
  summary: string;
  domain?: [number, number];
}) {
  return (
    <figure aria-label={summary} className="m-0">
      <Legend series={series} />
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: "#B9C4D0" }} minTickGap={28} />
          <YAxis tick={AXIS} tickLine={false} axisLine={false} width={52} domain={domain} tickFormatter={(v: number) => short(v, unit)} />
          <Tooltip
            cursor={{ stroke: "#5B6B82", strokeDasharray: "3 3" }}
            content={(p) => (
              <Tip active={p.active} payload={p.payload as readonly { payload?: Datum }[]} label={p.label} series={series} unit={unit} />
            )}
          />
          {series.map((s) => (
            <Line key={s.key} dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2} isAnimationActive={false}
              dot={data.length < 40 ? { r: 2.5, fill: s.color, strokeWidth: 0 } : false} activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </figure>
  );
}
