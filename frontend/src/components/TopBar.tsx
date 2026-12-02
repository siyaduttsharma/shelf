import type { SocketState } from "../hooks/useRecommendSocket";

interface Props {
  socket: SocketState;
  mode: string | null;
  onLog: () => void;
  onEvalLog: () => void;
  evalOpen: boolean;
}

const DOT: Record<SocketState, string> = {
  open: "bg-forest",
  connecting: "bg-ochre animate-pulse",
  closed: "bg-rust",
};

export default function TopBar({ socket, mode, onLog, onEvalLog, evalOpen }: Props) {
  return (
    <header className="border-b border-hairline bg-canvas/90 backdrop-blur sticky top-0 z-20">
      <div className="mx-auto max-w-[1440px] px-6 lg:px-10 h-16 flex items-center justify-between">
        <div className="flex items-baseline gap-4">
          <h1 className="font-serif text-[28px] font-medium tracking-[0.18em] leading-none">SHELF</h1>
          <span className="hidden md:inline font-serif italic text-plum/60 text-[15px]">
            a journal of things watched, heard &amp; read
          </span>
        </div>
        <div className="flex items-center gap-6">
          <span className="flex items-center gap-2 label" title={`WebSocket ${socket}`}>
            <span className={`h-[7px] w-[7px] rounded-full ${DOT[socket]}`} />
            {socket === "open" ? "live" : socket}
            {mode && <span className="text-plum/40">· {mode}</span>}
          </span>
          <button className="btn-ink" onClick={onLog}>
            + Log Media
          </button>
        </div>
      </div>
      <button
        onClick={onEvalLog}
        className={`absolute right-2 -bottom-[18px] font-mono text-[9.5px] uppercase tracking-[0.14em] px-1.5 py-0.5 border border-hairline bg-linen transition-colors ${
          evalOpen ? "text-rust" : "text-plum/50 hover:text-plum"
        }`}
      >
        Eval Log
      </button>
    </header>
  );
}
