import type { MediaItem } from "./types";

/** Local-first copy of everything logged from this browser.
 *  Render's free tier wipes the server's SQLite on every restart; this list lets
 *  the app re-send those items so they come back after a cold start. */
const KEY = "shelf.logged.v1";

export type LocalEntry = Omit<MediaItem, "id">;

const key = (x: { title: string; type: string }) => `${x.type}::${x.title.trim().toLowerCase()}`;

export function readLocal(): LocalEntry[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(v) ? v : [];
  } catch {
    return [];
  }
}

export function saveLocal(item: MediaItem) {
  const { id: _id, ...entry } = item;
  const rest = readLocal().filter((x) => key(x) !== key(entry));
  localStorage.setItem(KEY, JSON.stringify([entry, ...rest]));
}

/** Entries saved in this browser that the server no longer has. */
export function missingFrom(serverItems: MediaItem[]): LocalEntry[] {
  const have = new Set(serverItems.map(key));
  return readLocal().filter((x) => !have.has(key(x)));
}
