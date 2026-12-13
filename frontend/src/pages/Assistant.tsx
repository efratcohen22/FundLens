import { useMutation } from "@tanstack/react-query";
import { CircleAlert, CircleCheck, Send, Trash2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { COLORS, Lines, RankedBars } from "../components/charts";
import { EvidenceMark } from "../components/Evidence";
import { DataTable, PageTitle } from "../components/Panel";
import { Failure, Result } from "../components/states";
import { post, useApi, type ApiError } from "../lib/api";
import { asMonth, asQuarter, byUnit, count } from "../lib/format";
import type { AssistantAnswer, AssistantInfo, Unit } from "../lib/types";

const STORE = "fundlens.assistant";
const MAX_QUESTION = 500;

/** History stays in this browser tab. Nothing is saved on the server except the audit log. */
function restore(): AssistantAnswer[] {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(STORE) ?? "[]");
    return Array.isArray(saved) ? (saved as AssistantAnswer[]) : [];
  } catch {
    return [];
  }
}

function label(column: string, value: unknown): string {
  if (value === null || value === undefined) return "Not published";
  if (column === "month") return asMonth(String(value));
  if (column === "quarter") return asQuarter(String(value));
  return String(value);
}

function Chart({ answer }: { answer: AssistantAnswer }) {
  const { chart, rows, metrics } = answer;
  const y = chart?.y[0];
  const x = chart?.x;
  if (!chart || !y || !x || rows.length < 2) return null;
  const unit: Unit = metrics.find((m) => m.id === y)?.unit ?? "number";
  const name = metrics.find((m) => m.id === y)?.name ?? y;
  if (chart.type === "line") {
    return (
      <Lines summary={`${name} by ${x}`} height={220} unit={unit} series={[{ key: y, name, color: COLORS.teal }]}
        data={rows.map((r) => ({ label: label(x, r[x]), [y]: r[y] as number }))} />
    );
  }
  return <RankedBars unit={unit} max={unit === "percent" ? 1 : undefined} rows={rows.slice(0, 12).map((r) => ({ label: label(x, r[x]), value: r[y] as number | null }))} />;
}

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div>
      <h3 className="text-sm font-bold">{title}</h3>
      <ul className="mt-1 max-w-[75ch] list-disc space-y-1 pl-5 text-sm">
        {items.map((item) => <li key={item}>{item}</li>)}
      </ul>
    </div>
  );
}

function Answer({ answer, onAsk }: { answer: AssistantAnswer; onAsk: (q: string) => void }) {
  const failed = answer.checks.filter((c) => !c.passed);
  const unit = (key: string): Unit | undefined => answer.metrics.find((m) => m.id === key)?.unit;
  const columns = Object.keys(answer.rows[0] ?? {});
  return (
    <article className="rounded-md border border-line bg-paper p-5" aria-label={`Answer to: ${answer.question}`}>
      <p className="max-w-[60ch] font-display text-xl leading-snug font-bold">{answer.direct_answer}</p>
      <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-slate">
        {answer.metrics.map((m) => (
          <span key={m.id} className="inline-flex items-center gap-2"><EvidenceMark status={m.status} />{m.name}</span>
        ))}
        {answer.date_range && <span>{answer.date_range}</span>}
      </div>
      <div className="mt-5 space-y-5">
        <Chart answer={answer} />
        <List title="Evidence" items={answer.evidence} />
        <List title="Limits" items={answer.limitations} />
        <List title="Worth doing next" items={answer.recommendations} />
        {answer.metrics.length > 0 && <List title="Definitions" items={answer.metrics.map((m) => `${m.name}: ${m.definition}`)} />}
      </div>
      {answer.checks.length > 0 && (
        <details className="mt-5 border-t border-line pt-3 text-sm">
          <summary className={`inline-flex items-center gap-2 font-semibold ${failed.length ? "text-ochre-deep" : "text-teal-deep"}`}>
            {failed.length ? <CircleAlert className="size-4" aria-hidden /> : <CircleCheck className="size-4" aria-hidden />}
            {answer.checks.length - failed.length} of {answer.checks.length} checks passed
          </summary>
          <ul className="mt-2 space-y-1">
            {answer.checks.map((c) => (
              <li key={c.name}><span className="font-semibold">{c.passed ? "Passed" : "Failed"}:</span> {c.detail}</li>
            ))}
          </ul>
        </details>
      )}
      {answer.sql && (
        <details className="mt-3 border-t border-line pt-3 text-sm">
          <summary className="font-semibold">SQL and data ({count(answer.rows.length)} {answer.rows.length === 1 ? "row" : "rows"})</summary>
          <pre className="my-3 overflow-x-auto rounded bg-ink p-3 text-xs leading-relaxed text-white" tabIndex={0}>{answer.sql}</pre>
          {Object.keys(answer.sql_parameters).length > 0 && (
            <p className="mb-3 text-xs text-slate">Parameters: <code>{JSON.stringify(answer.sql_parameters)}</code></p>
          )}
          <DataTable
            caption="Query result"
            rows={answer.rows}
            columns={columns.map((key) => {
              const u = unit(key);
              return {
                head: answer.metrics.find((m) => m.id === key)?.name ?? key.replaceAll("_", " "),
                num: typeof answer.rows[0]?.[key] === "number",
                cell: (r: AssistantAnswer["rows"][number]) => (u ? byUnit(r[key] as number | null, u) : typeof r[key] === "number" ? count(r[key] as number) : label(key, r[key])),
              };
            })}
          />
          <p className="mt-2 text-xs text-slate">Source: {answer.sources.join(", ")}</p>
        </details>
      )}
      {answer.suggested_questions.length > 0 && (
        <div className="mt-5 flex flex-wrap gap-2">
          {answer.suggested_questions.map((q) => <button key={q} type="button" className="button h-auto! py-1.5 text-left font-normal!" onClick={() => onAsk(q)}>{q}</button>)}
        </div>
      )}
      <p className="mt-4 text-xs text-slate">
        {answer.mode === "live" ? `Written by ${answer.model} from the query result` : "Demo mode: written by fixed rules, not by a language model"}, in {count(answer.latency_ms)} ms
      </p>
    </article>
  );
}

export default function Assistant() {
  const info = useApi<AssistantInfo>("/assistant");
  const [history, setHistory] = useState(restore);
  const [question, setQuestion] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const ask = useMutation<AssistantAnswer, ApiError, string>({
    mutationFn: (text) => post<AssistantAnswer>("/assistant/ask", { question: text, previous_plan: history.at(-1)?.plan ?? null }),
    onSuccess: (answer) => {
      setHistory((current) => [...current, answer]);
      setQuestion("");
    },
  });

  useEffect(() => {
    sessionStorage.setItem(STORE, JSON.stringify(history.slice(-20)));
  }, [history]);
  useEffect(() => {
    if (ask.isPending || ask.isSuccess) end.current?.scrollIntoView({ block: "end" });
  }, [ask.isPending, ask.isSuccess, history.length]);

  const send = (text: string) => {
    if (text.trim().length >= 3 && !ask.isPending) ask.mutate(text.trim());
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    send(question);
  };

  return (
    <div className="mx-auto max-w-4xl">
      <PageTitle title="FundLens Assistant">
        Ask about funding, gifts or campaigns. Every number comes from a checked database query, and you can open the query behind it.
      </PageTitle>
      <Result query={info} label="assistant">
        {(i) => (
          <>
            {i.mode === "demo" && (
              <p className="mb-6 border-l-4 border-ochre bg-ochre-wash px-4 py-3 text-sm">
                <strong>Demo mode.</strong> No Claude API key is configured, so fixed rules read the question and write the answer. The figures are real. The wording is not from a language model.
              </p>
            )}
            {history.length === 0 && (
              <section aria-label="Suggested questions" className="mb-6">
                <h2 className="mb-2 font-bold">Try one of these</h2>
                <ul className="grid gap-2 md:grid-cols-2">
                  {i.suggested_questions.map((q) => (
                    <li key={q}>
                      <button type="button" className="button h-auto! w-full py-2.5 text-left font-normal!" onClick={() => send(q)}>{q}</button>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </Result>
      <ol className="space-y-8" aria-live="polite">
        {history.map((answer, n) => (
          <li key={n}>
            <h2 className="mb-2 font-sans text-base font-semibold text-slate">{answer.question}</h2>
            <Answer answer={answer} onAsk={send} />
          </li>
        ))}
        {ask.isPending && (
          <li>
            <h2 className="mb-2 font-sans text-base font-semibold text-slate">{ask.variables}</h2>
            <p role="status" className="text-sm text-slate">Querying the data…</p>
          </li>
        )}
      </ol>
      {ask.isError && <div className="mt-4"><Failure error={ask.error} retry={() => ask.variables && send(ask.variables)} /></div>}
      <div ref={end} className="h-28" />
      <form onSubmit={submit} className="sticky bottom-0 -mx-4 flex gap-2 border-t border-line bg-ground px-4 py-4">
        <label className="flex-1">
          <span className="sr-only">Your question</span>
          <input className="field h-11! w-full text-base!" maxLength={MAX_QUESTION} placeholder="How much was collected in 2018?" value={question}
            onChange={(e) => setQuestion(e.target.value)} />
        </label>
        <button type="submit" className="button button-primary h-11!" disabled={ask.isPending || question.trim().length < 3}>
          <Send className="size-4" aria-hidden /> Ask
        </button>
        {history.length > 0 && (
          <button type="button" className="button h-11!" onClick={() => { setHistory([]); ask.reset(); }}>
            <Trash2 className="size-4" aria-hidden /> Clear
          </button>
        )}
      </form>
    </div>
  );
}
