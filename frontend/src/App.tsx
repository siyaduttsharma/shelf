import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { missingFrom, saveLocal } from "./localLog";
import EvalLogDrawer from "./components/EvalLogDrawer";
import LibraryPanel from "./components/LibraryPanel";
import LogMediaModal from "./components/LogMediaModal";
import RecommendPanel from "./components/RecommendPanel";
import TopBar from "./components/TopBar";
import { useRecommendSocket } from "./hooks/useRecommendSocket";
import type { DoneSummary, Intercepted, MediaItem, RecEvent, StreamEvent } from "./types";

export default function App() {
  const [items, setItems] = useState<MediaItem[]>([]);
  const [mcp, setMcp] = useState<boolean | null>(null);
  const [mode, setMode] = useState<string | null>(null);
  const [logOpen, setLogOpen] = useState(false);
  const [evalOpen, setEvalOpen] = useState(false);
  const [evalKey, setEvalKey] = useState(0);

  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<string[]>([]);
  const [alerts, setAlerts] = useState<{ content: string; intercepted: Intercepted[] }[]>([]);
  const [recs, setRecs] = useState<RecEvent[]>([]);
  const [done, setDone] = useState<DoneSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .library()
      .then(async (r) => {
        setItems(r.items);
        // After a server restart, re-send anything logged from this browser.
        const missing = missingFrom(r.items);
        if (!missing.length) return;
        const restored = await Promise.all(missing.map((m) => api.log(m).catch(() => null)));
        const ok = restored.filter((x): x is MediaItem => x !== null);
        if (ok.length) setItems((xs) => [...ok, ...xs]);
      })
      .catch(() => setItems([]));
    api.mcpStatus().then((s) => setMcp(s.connected)).catch(() => setMcp(false));
    api.health().then((h) => setMode(h.mode)).catch(() => undefined);
  }, []);

  const onEvent = useCallback((e: StreamEvent) => {
    switch (e.type) {
      case "status":
        setStatus((s) => [...s, e.content]);
        break;
      case "eval_alert":
        setAlerts((a) => [...a, { content: e.content, intercepted: e.intercepted }]);
        break;
      case "recommendation":
        setRecs((r) => [...r, e]);
        break;
      case "done":
        setDone(e.summary);
        setBusy(false);
        setEvalKey((k) => k + 1);
        break;
      case "error":
        setError(e.content);
        setBusy(false);
        break;
    }
  }, []);

  const { state, send } = useRecommendSocket(onEvent);

  const ask = (prompt: string) => {
    setStatus([]);
    setAlerts([]);
    setRecs([]);
    setDone(null);
    setError(null);
    if (send(prompt)) setBusy(true);
    else setError("Not connected — retrying the socket…");
  };

  return (
    <div className="min-h-screen">
      <TopBar
        socket={state}
        mode={mode}
        onLog={() => setLogOpen(true)}
        onEvalLog={() => setEvalOpen((o) => !o)}
        evalOpen={evalOpen}
      />
      <main className="mx-auto max-w-[1440px] px-6 lg:px-10 py-10 grid grid-cols-1 lg:grid-cols-[minmax(300px,30%)_1fr] gap-10 lg:gap-14">
        <div className="lg:sticky lg:top-24 lg:h-[calc(100vh-8rem)]">
          <LibraryPanel items={items} mcp={mcp} />
        </div>
        <RecommendPanel
          busy={busy}
          connected={state === "open"}
          status={status}
          alerts={alerts}
          recs={recs}
          done={done}
          error={error}
          onAsk={ask}
        />
      </main>
      <LogMediaModal open={logOpen} onClose={() => setLogOpen(false)} onLogged={(it) => {
          saveLocal(it);
          setItems((xs) => [it, ...xs.filter((x) => x.id !== it.id)]);
        }} />
      <EvalLogDrawer open={evalOpen} onClose={() => setEvalOpen(false)} refreshKey={evalKey} />
    </div>
  );
}
