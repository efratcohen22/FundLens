import { BookOpen, Database, FileSearch, HeartHandshake, LayoutDashboard, Megaphone, Menu, MessageSquareText, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

import { useApi } from "../lib/api";
import { useFilters } from "../lib/filters";
import { asDay, asMonth } from "../lib/format";
import type { EtlStatus, FilterOptions } from "../lib/types";
import { FilterBar } from "./FilterBar";

const NAV = [
  { to: "/", label: "Executive dashboard", icon: LayoutDashboard, filtered: true },
  { to: "/donors", label: "Donor intelligence", icon: HeartHandshake, filtered: true },
  { to: "/campaigns", label: "Campaign analytics", icon: Megaphone, filtered: true },
  { to: "/assistant", label: "FundLens Assistant", icon: MessageSquareText },
  { to: "/data-quality", label: "Data quality", icon: FileSearch },
  { to: "/glossary", label: "Metric glossary", icon: BookOpen },
  { to: "/methodology", label: "Sources and methodology", icon: Database },
];

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <img src="/favicon.svg" alt="" className="size-8" />
      <div className="leading-tight">
        <p className="font-display text-xl font-bold tracking-tight">FundLens</p>
        <p className="text-xs text-slate">Fundraising Intelligence Platform</p>
      </div>
    </div>
  );
}

function Freshness() {
  const etl = useApi<EtlStatus>("/etl/status").data;
  const range = useApi<FilterOptions>("/filters").data;
  const run = etl?.last_success;
  return (
    <dl className="space-y-2 text-xs text-slate">
      <div>
        <dt className="font-semibold text-ink">Data covers</dt>
        <dd>{range ? `${asMonth(range.date_min)} to ${asMonth(range.date_max)}` : "…"}</dd>
      </div>
      <div>
        <dt className="font-semibold text-ink">Last load</dt>
        <dd>{run?.finished_at ? asDay(run.finished_at) : "…"}</dd>
      </div>
    </dl>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const { query } = useFilters();
  const page = NAV.find((n) => n.to === pathname);

  useEffect(() => {
    document.title = page ? `${page.label} | FundLens` : "FundLens";
    window.scrollTo(0, 0);
  }, [page, pathname]);

  const nav = (
    <nav aria-label="Main">
      <ul className="space-y-0.5">
        {NAV.map(({ to, label, icon: Icon, filtered }) => (
          <li key={to}>
            <NavLink
              to={{ pathname: to, search: filtered && query ? `?${query}` : "" }}
              end={to === "/"}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded px-3 py-2 text-sm ${isActive ? "bg-teal-wash font-semibold text-teal-deep" : "hover:bg-ground"}`
              }
            >
              <Icon className="size-4 shrink-0" aria-hidden />
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );

  return (
    <div className="lg:grid lg:min-h-screen lg:grid-cols-[15.5rem_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-30 focus:bg-paper focus:p-3">
        Skip to content
      </a>
      <aside className="border-line bg-paper max-lg:border-b lg:border-r">
        <div className="flex flex-col gap-6 p-4 lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto">
          <div className="flex items-center justify-between">
            <Brand />
            <button type="button" className="button lg:hidden" aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>
              {open ? <X className="size-4" aria-hidden /> : <Menu className="size-4" aria-hidden />}
              Menu
            </button>
          </div>
          <div id="menu" className={`${open ? "flex" : "hidden"} flex-1 flex-col justify-between gap-6 lg:flex`}>
            {nav}
            <div className="space-y-4 px-3">
              <Freshness />
              <p className="text-xs text-slate">Portfolio project on public Goteo.org data. Not affiliated with Goteo or any charity.</p>
            </div>
          </div>
        </div>
      </aside>
      <div className="min-w-0">
        {page?.filtered && (
          <div className="z-20 border-b border-line bg-paper px-4 py-3 lg:sticky lg:top-0 lg:px-8">
            <FilterBar />
          </div>
        )}
        <main id="main" className="mx-auto max-w-[90rem] px-4 py-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
