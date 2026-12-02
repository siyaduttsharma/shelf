import { useState } from "react";
import type { DoneSummary, Intercepted, RecEvent } from "../types";
import RecCard from "./RecCard";

export const DEMO_PROMPTS = [
  "Something like Arrival, but under two hours",
  "History podcasts under 45 minutes for my commute",
  "Practical essays on LLM evals and guardrails",
  "Quiet films about routine, like Perfect Days",
  "Hallucination stress test: obscure 1970s Baltic experimental radio podcasts",
];

interface Props {
  busy: boolean;
  connected: boolean;
  status: string[];
  alerts: { content: string; intercepted: Intercepted[] }[];
  recs: RecEvent[];
  done: DoneSummary | null;
  error: string | null;
  onAsk: (prompt: string) => void;
}

export default function RecommendPanel({ busy, connected, status, alerts, recs, done, error, onAsk }: Props) {
  const [prompt, setPrompt] = useState("");
  const submit = (p: string) => {
    if (!p.trim() || busy) return;
    setPrompt(p);
    onAsk(p.trim());
  };

  return (
    <section className="flex flex-col min-h-0">
      <div className="card p-6 md:p-8">
        <label htmlFor="prompt" className="label">
          What are you in the mood for?
        </label>
        <form
          className="mt-3 flex items-end gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            submit(prompt);
          }}
        >
          <textarea
            id="prompt"
            rows={2}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(prompt);
              }
            }}
            placeholder="A slow film for a rainy Sunday, a podcast for a 30-minute walk…"
            className="flex-1 resize-none bg-transparent font-serif text-[22px] leading-snug placeholder:italic placeholder:text-plum/35 border-b border-hairline focus:border-plum outline-none pb-2"
          />
          <button className="btn-ink" disabled={busy || !connected || !prompt.trim()}>
            {busy ? "Curating…" : "Recommend"}
          </button>
        </form>
        <div className="mt-5 flex flex-wrap gap-x-5 gap-y-2">
          {DEMO_PROMPTS.map((p) => (
            <button
              key={p}
              onClick={() => submit(p)}
              disabled={busy || !connected}
              className={`text-left text-[13px] disabled:opacity-40 ${
                p.startsWith("Hallucination") ? "font-mono text-[11.5px] text-rust" : "link-rust"
              }`}
            >
              {p.startsWith("Hallucination") ? "⚑ Hallucination Stress Test" : p}
            </button>
          ))}
        </div>
      </div>

      {(busy || status.length > 0) && (
        <div className="mt-6 flex items-start gap-3 font-mono text-[11.5px] text-plum/70">
          <span className={`mt-[5px] h-[7px] w-[7px] rounded-full ${busy ? "bg-rust animate-pulse" : "bg-hairline"}`} />
          <ol className="space-y-1">
            {status.slice(-4).map((s, i, arr) => (
              <li key={i} className={i === arr.length - 1 && busy ? "text-plum" : "text-plum/45"}>
                {s}
              </li>
            ))}
          </ol>
        </div>
      )}

      {alerts.map((a, i) => (
        <div key={i} className="mt-3 border-l-2 border-rust pl-3 py-1 animate-rise">
          <div className="text-[13px] text-rust font-medium">{a.content}</div>
          {a.intercepted.map((x) => (
            <div key={x.title} className="font-mono text-[10.5px] text-plum/55 mt-0.5">
              <span className="line-through decoration-rust/60">{x.title}</span> · score {x.guardrail_score.toFixed(2)} ·{" "}
              {x.reasons[0]}
            </div>
          ))}
        </div>
      ))}

      {error && <div className="mt-4 text-[13px] text-rust">{error}</div>}

      <div className="mt-6 space-y-5">
        {recs.map((r, i) => (
          <RecCard key={`${r.data.title}-${i}`} ev={r} index={i} />
        ))}
      </div>

      {!busy && recs.length === 0 && !done && (
        <div className="mt-16 text-center font-serif italic text-plum/40 text-lg">
          Ask for something, or try one of the prompts above.
        </div>
      )}

      {done && (
        <footer className="mt-6 pt-4 rule font-serif italic text-[14px] text-plum/60">
          {done.delivered} of {done.requested} recommendations verified against live sources
          {done.intercepted > 0 && (
            <>
              {" "}· <span className="text-rust not-italic font-sans text-[13px]">{done.intercepted} intercepted</span> before
              reaching you ({done.intercepted_titles.join(", ")})
            </>
          )}
          {" "}· avg guardrail {done.avg_guardrail_score.toFixed(2)} · {(done.total_ms / 1000).toFixed(1)}s
        </footer>
      )}
    </section>
  );
}
