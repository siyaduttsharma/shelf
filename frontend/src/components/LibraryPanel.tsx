import { useMemo, useState } from "react";
import type { MediaItem, MediaType } from "../types";
import CoverArt from "./CoverArt";
import Stars from "./Stars";

const FILTERS: { key: MediaType | "all"; label: string }[] = [
  { key: "all", label: "All" },
  { key: "movie", label: "Movies" },
  { key: "podcast", label: "Podcasts" },
  { key: "article", label: "Articles" },
];

const THUMB: Record<MediaType, string> = { movie: "w-12", podcast: "w-14", article: "w-20" };

export default function LibraryPanel({ items, mcp }: { items: MediaItem[]; mcp: boolean | null }) {
  const [filter, setFilter] = useState<MediaType | "all">("all");
  const shown = useMemo(() => (filter === "all" ? items : items.filter((i) => i.type === filter)), [items, filter]);

  return (
    <aside className="flex flex-col min-h-0 h-full">
      <div className="flex items-baseline justify-between">
        <h2 className="font-serif text-2xl">My Library</h2>
        <span className="label">{shown.length} entries</span>
      </div>
      <nav className="mt-4 flex gap-5 border-b border-hairline">
        {FILTERS.map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`tab -mb-px ${filter === f.key ? "border-rust text-plum" : "border-transparent text-plum/50 hover:text-plum"}`}
          >
            {f.label}
          </button>
        ))}
      </nav>

      <ul className="mt-3 flex-1 overflow-y-auto scroll-quiet pr-2 -mr-2">
        {shown.map((it) => (
          <li key={it.id} className="group flex gap-3 py-3 border-b border-hairline/70 last:border-0">
            <CoverArt src={it.cover_url} title={it.title} creator={it.creator} type={it.type} className={THUMB[it.type]} />
            <div className="min-w-0 flex-1">
              <div className="font-serif text-[16px] leading-snug text-plum truncate" title={it.title}>
                {it.title}
              </div>
              <div className="font-mono text-[10.5px] text-plum/55 truncate">{it.creator}</div>
              <div className="mt-1 flex items-center gap-3">
                <Stars value={it.rating} className="text-[11px]" />
                <span className="font-mono text-[9.5px] text-plum/40">{it.consumed_at}</span>
              </div>
              {it.notes && (
                <p className="mt-1 text-[12px] leading-snug text-plum/60 line-clamp-2 group-hover:line-clamp-none">
                  {it.notes}
                </p>
              )}
            </div>
          </li>
        ))}
      </ul>

      <div className="pt-3 mt-2 border-t border-hairline flex items-center gap-2 label">
        <span className={`h-[6px] w-[6px] rounded-full ${mcp ? "bg-forest" : mcp === false ? "bg-rust" : "bg-hairline"}`} />
        Local Context: {mcp ? "Connected (MCP)" : mcp === false ? "Unavailable" : "…"}
      </div>
    </aside>
  );
}
