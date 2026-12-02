import type { RecEvent } from "../types";
import CoverArt from "./CoverArt";

const WIDTH = { movie: "w-36 md:w-40", podcast: "w-36 md:w-44", article: "w-44 md:w-64" } as const;
const KIND = { movie: "Film", podcast: "Podcast", article: "Essay" } as const;

export default function RecCard({ ev, index }: { ev: RecEvent; index: number }) {
  const r = ev.data;
  return (
    <article
      className="card animate-rise flex flex-col sm:flex-row gap-6 p-5 md:p-6"
      style={{ animationDelay: `${index * 60}ms` }}
    >
      <CoverArt src={r.cover_url} title={r.title} creator={r.creator} type={r.type} size="lg" className={WIDTH[r.type]} />
      <div className="min-w-0 flex-1 flex flex-col">
        <div className="flex items-center gap-3 label">
          <span className="text-rust">{String(index + 1).padStart(2, "0")}</span>
          <span>{KIND[r.type]}</span>
          <span className="text-plum/30">/</span>
          <span>{r.duration}</span>
        </div>
        <h3 className="mt-2 font-serif text-[28px] leading-[1.1] font-medium">
          {r.url ? (
            <a href={r.url} target="_blank" rel="noreferrer" className="hover:text-rust transition-colors">
              {r.title}
            </a>
          ) : (
            r.title
          )}
        </h3>
        <div className="mt-1 font-serif italic text-plum/70">{r.creator}</div>
        <p className="mt-4 text-[14.5px] leading-relaxed text-plum/85 max-w-prose">{r.reasoning}</p>

        <div className="mt-auto pt-5 flex flex-wrap items-center gap-x-4 gap-y-1">
          <span className="text-forest text-[13px] font-medium">✓ Verified • {ev.verified_source}</span>
          <span className="font-mono text-[10px] text-plum/45" title="Verification ID">
            {ev.verification_id}
          </span>
          <span className="font-mono text-[10px] text-plum/45" title="guardrail_score = 0.30·L1 + 0.50·L2 + 0.20·L3">
            guardrail {ev.guardrail_score.toFixed(2)}
          </span>
          {ev.attempt > 0 && <span className="font-mono text-[10px] text-rust/80">replacement · retry {ev.attempt}</span>}
        </div>
      </div>
    </article>
  );
}
