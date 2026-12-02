import { useEffect, useState } from "react";
import { api } from "../api";
import type { EvalSummary } from "../types";

function Stat({ label, value, tone = "" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="border-r border-hairline last:border-0 pr-4">
      <div className="label">{label}</div>
      <div className={`mt-1 font-serif text-[26px] leading-none ${tone}`}>{value}</div>
    </div>
  );
}

const pct = (n: number) => `${Math.round(n * 100)}%`;

/** The full guardrail scorecard for demos. Re-fetches whenever `refreshKey` changes. */
export default function EvalLogDrawer({ open, onClose, refreshKey }: { open: boolean; onClose: () => void; refreshKey: number }) {
  const [data, setData] = useState<EvalSummary | null>(null);

  useEffect(() => {
    if (open) api.evalSummary().then(setData).catch(() => setData(null));
  }, [open, refreshKey]);

  return (
    <div
      className={`fixed inset-y-0 right-0 z-30 w-full max-w-[560px] bg-linen border-l border-hairline transform transition-transform duration-300 ${
        open ? "translate-x-0" : "translate-x-full"
      } flex flex-col`}
      aria-hidden={!open}
    >
      <div className="px-7 h-16 flex items-center justify-between border-b border-hairline">
        <h2 className="font-serif text-[22px]">Guardrail scorecard</h2>
        <button onClick={onClose} className="label hover:text-plum">
          close
        </button>
      </div>
      {!data ? (
        <div className="p-7 font-serif italic text-plum/50">No evaluations yet.</div>
      ) : (
        <div className="flex-1 overflow-y-auto scroll-quiet px-7 py-6">
          <div className="grid grid-cols-4 gap-4">
            <Stat label="Scored" value={String(data.candidates_scored)} />
            <Stat label="Delivered" value={String(data.delivered)} tone="text-forest" />
            <Stat label="Intercepted" value={String(data.intercepted)} tone="text-rust" />
            <Stat label="Avg score" value={data.avg_guardrail_score.toFixed(2)} />
          </div>

          <div className="mt-6 rule pt-4">
            <div className="label mb-2">Layer averages · weights</div>
            {[
              ["L1 Schema · duplicate · constraints", "schema_duplicate_constraint", "0.30"],
              ["L2 Live existence", "existence", "0.50"],
              ["L3 Reasoning groundedness", "groundedness", "0.20"],
            ].map(([name, key, w]) => (
              <div key={key} className="flex items-center gap-3 py-1">
                <span className="text-[12.5px] w-60">{name}</span>
                <div className="flex-1 h-[5px] bg-canvas">
                  <div className="h-full bg-plum" style={{ width: pct(data.avg_layer_scores[key] ?? 0) }} />
                </div>
                <span className="font-mono text-[10.5px] w-20 text-right text-plum/60">
                  {(data.avg_layer_scores[key] ?? 0).toFixed(2)} × {w}
                </span>
              </div>
            ))}
            <div className="mt-2 font-mono text-[10.5px] text-plum/50">
              {data.runs} runs · avg {Math.round(data.avg_run_latency_ms)} ms/run · guardrail{" "}
              {Math.round(data.avg_guardrail_latency_ms)} ms · pass rate {pct(data.pass_rate)}
            </div>
          </div>

          <div className="mt-6 rule pt-4">
            <div className="label mb-1">Recent candidates</div>
            <ul>
              {data.recent.map((r, i) => (
                <li key={i} className="py-3 border-b border-hairline/70 last:border-0">
                  <div className="flex items-baseline gap-3">
                    <span className={`font-mono text-[11px] w-10 ${r.passed ? "text-forest" : "text-rust"}`}>
                      {r.guardrail_score.toFixed(2)}
                    </span>
                    <span className={`font-serif text-[15.5px] flex-1 truncate ${r.passed ? "" : "line-through decoration-rust/60"}`}>
                      {r.title}
                    </span>
                    <span className="label">{r.type}</span>
                  </div>
                  <div className="ml-[52px] mt-0.5 font-mono text-[10px] text-plum/50">
                    L1 {r.layers.l1.toFixed(2)} · L2 {r.layers.l2.toFixed(2)} · L3 {r.layers.l3.toFixed(2)} ·{" "}
                    {r.passed ? `✓ ${r.verified_source} ${r.verification_id ?? ""}` : "intercepted"}
                    {r.attempt > 0 && ` · retry ${r.attempt}`}
                  </div>
                  {!r.passed && r.reasons.length > 0 && (
                    <div className="ml-[52px] mt-0.5 text-[11.5px] text-rust/90">{r.reasons.join(" · ")}</div>
                  )}
                  <div className="ml-[52px] mt-0.5 text-[11px] italic text-plum/40 truncate">“{r.prompt}”</div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
