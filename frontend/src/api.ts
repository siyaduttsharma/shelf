import type { EvalSummary, MediaItem, MediaType } from "./types";

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const api = {
  library: (type?: MediaType) =>
    fetch(`/api/library${type ? `?type=${type}` : ""}`).then((r) => json<{ items: MediaItem[] }>(r)),
  log: (body: Omit<MediaItem, "id" | "consumed_at"> & { consumed_at?: string }) =>
    fetch("/api/library/log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then((r) => json<MediaItem>(r)),
  evalSummary: () => fetch("/api/eval-summary").then((r) => json<EvalSummary>(r)),
  mcpStatus: () =>
    fetch("/api/mcp/status").then((r) => json<{ connected: boolean; resources?: string[] }>(r)),
  health: () => fetch("/api/health").then((r) => json<{ mode: string; movie_verifier: string }>(r)),
};
