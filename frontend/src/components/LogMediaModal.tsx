import { useEffect, useState } from "react";
import { api } from "../api";
import type { MediaItem, MediaType } from "../types";

interface Props {
  open: boolean;
  onClose: () => void;
  onLogged: (item: MediaItem) => void;
}

const empty = { title: "", creator: "", type: "movie" as MediaType, rating: 4, notes: "", cover_url: "" };

export default function LogMediaModal({ open, onClose, onLogged }: Props) {
  const [form, setForm] = useState(empty);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  const set = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) => setForm((f) => ({ ...f, [k]: v }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setErr(null);
    try {
      const item = await api.log(form);
      onLogged(item);
      setForm(empty);
      onClose();
    } catch (x) {
      setErr(String(x));
    } finally {
      setSaving(false);
    }
  };

  const field = "w-full bg-transparent border-b border-hairline focus:border-plum outline-none py-1.5 text-[15px]";
  return (
    <div className="fixed inset-0 z-40 bg-plum/30 flex items-center justify-center p-4" onClick={onClose}>
      <form
        onClick={(e) => e.stopPropagation()}
        onSubmit={submit}
        className="card w-full max-w-lg p-8 animate-rise shadow-[0_20px_60px_-20px_rgba(54,29,46,0.35)]"
      >
        <div className="flex items-baseline justify-between">
          <h2 className="font-serif text-[26px]">Log media</h2>
          <button type="button" onClick={onClose} className="label hover:text-plum">
            close
          </button>
        </div>

        <div className="mt-6 flex gap-6">
          {(["movie", "podcast", "article"] as MediaType[]).map((t) => (
            <button
              type="button"
              key={t}
              onClick={() => set("type", t)}
              className={`tab ${form.type === t ? "border-rust text-plum" : "border-transparent text-plum/50"}`}
            >
              {t}
            </button>
          ))}
        </div>

        <label className="block mt-6">
          <span className="label">Title</span>
          <input required className={`${field} font-serif text-xl`} value={form.title} onChange={(e) => set("title", e.target.value)} />
        </label>
        <label className="block mt-4">
          <span className="label">{form.type === "movie" ? "Director" : form.type === "podcast" ? "Host / network" : "Author"}</span>
          <input required className={field} value={form.creator} onChange={(e) => set("creator", e.target.value)} />
        </label>
        <div className="mt-4">
          <span className="label">Rating</span>
          <div className="mt-1 flex gap-1 text-2xl">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                type="button"
                key={n}
                onClick={() => set("rating", n)}
                className={n <= form.rating ? "text-ochre" : "text-hairline hover:text-ochre/60"}
                aria-label={`${n} stars`}
              >
                ★
              </button>
            ))}
          </div>
        </div>
        <label className="block mt-4">
          <span className="label">Notes</span>
          <textarea rows={2} className={`${field} resize-none`} value={form.notes} onChange={(e) => set("notes", e.target.value)} />
        </label>
        <label className="block mt-4">
          <span className="label">Cover URL (optional)</span>
          <input className={`${field} font-mono text-[12px]`} value={form.cover_url} onChange={(e) => set("cover_url", e.target.value)} />
        </label>

        {err && <p className="mt-4 text-[13px] text-rust">{err}</p>}
        <div className="mt-8 flex justify-end">
          <button className="btn-ink" disabled={saving}>
            {saving ? "Saving…" : "Add to shelf"}
          </button>
        </div>
      </form>
    </div>
  );
}
