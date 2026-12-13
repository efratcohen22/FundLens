import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";

import { App } from "./App";
import type { AssistantAnswer, MetricValue } from "./lib/types";

// Component tests use small invented responses. The real API is covered by tests/e2e.
const metric = (changes: Partial<MetricValue>): MetricValue => ({
  id: "total_collected_funding", name: "Total Collected Funding", unit: "eur", status: "supported", value: 1234, formatted: "€1,234",
  definition: "Money collected.", limitations: "Test only.", reason: null, alternatives: [], ignores_date_filter: false, ...changes,
});

const answer: AssistantAnswer = {
  mode: "demo", question: "Total?", status: "answered", direct_answer: "Total was €1,234.", evidence: ["One fact"], date_range: "2018",
  metrics: [{ id: "total_collected_funding", name: "Total Collected Funding", status: "supported", unit: "eur", definition: "Money collected.", limitations: "" }],
  sources: ["Test view"], sql: "SELECT 1234 AS total_collected_funding", sql_parameters: {}, rows: [{ total_collected_funding: 1234 }], chart: null,
  limitations: [], recommendations: [], checks: [{ name: "sql_guard", passed: true, detail: "Read-only query" }], suggested_questions: [],
  plan: { intent: "metric_value" }, latency_ms: 5, model: null,
};

const responses: Record<string, unknown> = {
  "/filters": {
    funding_types: ["Standard crowdfunding"], categories: ["Education", "Culture"], date_min: "2017-02-08", date_max: "2019-06-03",
    stable_start: "2017-05-01", stable_end: "2019-02-28",
  },
  "/etl/status": { last_success: null, runs: [] },
  "/kpis/executive": [metric({}), metric({ id: "donor_retention_rate", name: "Donor Retention Rate", status: "unsupported", value: null, formatted: "N/A", reason: "No persistent donor ID." })],
  "/funding/trend": [],
  "/breakdown": { dimension: "category", metrics: [], rows: [] },
  "/assistant": { mode: "demo", model: null, suggested_questions: ["How much was collected?"] },
  "/assistant/ask": answer,
};

let calls: { path: string; search: URLSearchParams; body: unknown }[];
let broken: Set<string>;

beforeEach(() => {
  calls = [];
  broken = new Set();
  sessionStorage.clear();
  window.scrollTo = vi.fn() as typeof window.scrollTo;
  Element.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal("fetch", (input: string, init?: RequestInit) => {
    const url = new URL(input, "http://test");
    const path = url.pathname.replace("/api/v1", "");
    calls.push({ path, search: url.searchParams, body: init?.body ? JSON.parse(String(init.body)) : null });
    return Promise.resolve(
      broken.has(path) ? Response.json({ detail: "The database is not available" }, { status: 503 }) : Response.json(responses[path] ?? []),
    );
  });
});

function open(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

test("an unsupported metric shows N/A with its reason", async () => {
  open("/");
  const figures = await screen.findByRole("region", { name: "Key figures" });
  expect(await within(figures).findByText("N/A")).toBeInTheDocument();
  expect(within(figures).getByText("Not in the data")).toBeInTheDocument();
  expect(within(figures).getByText("No persistent donor ID.")).toBeInTheDocument();
});

test("a filter reaches every query and can be reset", async () => {
  const user = open("/");
  await user.selectOptions(await screen.findByLabelText("Filter by categories"), await screen.findByRole("option", { name: "Education" }));
  await waitFor(() => {
    for (const path of ["/kpis/executive", "/funding/trend", "/breakdown"]) {
      expect(calls.some((c) => c.path === path && c.search.get("category") === "Education")).toBe(true);
    }
  });
  await user.click(screen.getByRole("button", { name: "Reset" }));
  expect(screen.getByLabelText("Filter by categories")).toHaveValue("");
});

test("filters are read from the address", async () => {
  open("/?category=Culture");
  await waitFor(() => expect(calls.find((c) => c.path === "/kpis/executive")?.search.get("category")).toBe("Culture"));
});

test("an empty result explains itself", async () => {
  open("/");
  expect((await screen.findAllByText("Nothing in the data matches these filters.")).length).toBeGreaterThan(0);
});

test("a failed request shows the reason and can be retried", async () => {
  broken.add("/kpis/executive");
  const user = open("/");
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("The database is not available");
  broken.clear();
  await user.click(within(alert).getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("€1,234")).toBeInTheDocument();
});

test("the assistant labels demo answers and sends the plan with a follow-up", async () => {
  const user = open("/assistant");
  expect(await screen.findByText("Demo mode.")).toBeInTheDocument();
  await user.type(screen.getByLabelText("Your question"), "Total?{Enter}");
  expect(await screen.findByText("Total was €1,234.")).toBeInTheDocument();
  expect(screen.getByText(/not by a language model/)).toBeInTheDocument();
  expect(screen.getByText("1 of 1 checks passed")).toBeInTheDocument();
  await user.type(screen.getByLabelText("Your question"), "and by month?{Enter}");
  await waitFor(() => {
    const asked = calls.filter((c) => c.path === "/assistant/ask").map((c) => c.body as { previous_plan: unknown });
    expect(asked.map((b) => b.previous_plan)).toEqual([null, answer.plan]);
  });
});

test("an unknown address offers a way back", async () => {
  open("/nope");
  expect(await screen.findByText("This page does not exist")).toBeInTheDocument();
});
