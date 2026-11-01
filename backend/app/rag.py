"""Embedded vector index: Gemini embeddings + cosine similarity in NumPy.

No vector DB, no PyTorch. The whole library's matrix is ~80 x 3072 float32
(about 1 MB), cached in memory and rebuilt when the library changes.

Without a GEMINI_API_KEY, a deterministic feature-hashing embedder is used so
the app and tests still run (offline demo mode). Rows embedded by a different
model are re-embedded automatically.
"""
from __future__ import annotations

import hashlib
import re
import threading
from typing import Any, Protocol

import numpy as np

from . import config, db

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "of", "and", "or", "to", "in", "on", "for", "with", "is", "by", "it",
         "this", "that", "my", "me", "i", "about", "like", "something", "some", "want", "under"}


class Embedder(Protocol):
    name: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class HashEmbedder:
    """Offline fallback: unigram+bigram feature hashing, L2-normalised."""

    name = "hash-512"
    dim = 512

    def _vec(self, text: str) -> list[float]:
        toks = [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        v = np.zeros(self.dim, dtype=np.float32)
        for f in feats:
            h = int(hashlib.md5(f.encode()).hexdigest(), 16)
            v[h % self.dim] += 1.0 if (h >> 9) & 1 else -1.0
        n = np.linalg.norm(v)
        return (v / n if n else v).tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class GeminiEmbedder:
    """Gemini embeddings through the LangChain Google GenAI integration."""

    def __init__(self) -> None:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        self.name = config.GEMINI_EMBED_MODEL
        self._emb = GoogleGenerativeAIEmbeddings(
            model=config.GEMINI_EMBED_MODEL, google_api_key=config.GEMINI_API_KEY
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._emb.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._emb.embed_query(text)


_embedder: Embedder | None = None
_lock = threading.Lock()
_cache: dict[str, Any] = {"matrix": None, "items": None}


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        _embedder = GeminiEmbedder() if config.llm_enabled() else HashEmbedder()
    return _embedder


def item_text(item: dict[str, Any]) -> str:
    return (
        f"{item['type']}: {item['title']} by {item['creator']}. "
        f"Rated {item['rating']}/5. Notes: {item.get('notes') or ''}"
    )


def invalidate() -> None:
    with _lock:
        _cache["matrix"] = None
        _cache["items"] = None


def ensure_embeddings(batch_size: int = 32) -> int:
    """Embed any row that is missing a vector or was embedded by another model."""
    emb = get_embedder()
    items, blobs, models = db.all_embeddings()
    todo = [it for it, b, m in zip(items, blobs, models) if b is None or m != emb.name]
    for i in range(0, len(todo), batch_size):
        chunk = todo[i : i + batch_size]
        vecs = emb.embed_documents([item_text(it) for it in chunk])
        for it, v in zip(chunk, vecs):
            db.set_embedding(it["id"], np.asarray(v, dtype=np.float32), emb.name)
    if todo:
        invalidate()
    return len(todo)


def embed_new_item(item_id: int, item: dict[str, Any]) -> None:
    emb = get_embedder()
    vec = emb.embed_documents([item_text(item)])[0]
    db.set_embedding(item_id, np.asarray(vec, dtype=np.float32), emb.name)
    invalidate()


def _load_matrix() -> tuple[np.ndarray, list[dict[str, Any]]]:
    with _lock:
        if _cache["matrix"] is not None:
            return _cache["matrix"], _cache["items"]
    ensure_embeddings()
    items, blobs, _ = db.all_embeddings()
    pairs = [(it, np.frombuffer(b, dtype=np.float32)) for it, b in zip(items, blobs) if b]
    if not pairs:
        mat = np.zeros((0, 1), dtype=np.float32)
        kept: list[dict[str, Any]] = []
    else:
        kept = [p[0] for p in pairs]
        mat = np.vstack([p[1] for p in pairs])
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        mat = mat / np.where(norms == 0, 1, norms)
    with _lock:
        _cache["matrix"], _cache["items"] = mat, kept
    return mat, kept


def _lexical_search(query: str, limit: int, media_type: str | None) -> list[dict[str, Any]]:
    """Fallback when the embedding API is unavailable: fuzzy keyword match."""
    from rapidfuzz import fuzz

    items = [it for it in db.list_items(media_type)]
    scored = sorted(((fuzz.token_set_ratio(query.lower(), item_text(it).lower()) / 100, it) for it in items),
                    key=lambda x: -x[0])
    return [{**it, "similarity": round(s, 4), "retrieval": "lexical-fallback"} for s, it in scored[:limit]]


def search_history(query: str, limit: int = 5, media_type: str | None = None) -> list[dict[str, Any]]:
    """Top-k library items by cosine similarity to the query (lexical fallback on API errors)."""
    try:
        return _vector_search(query, limit, media_type)
    except Exception:  # noqa: BLE001 - e.g. Gemini quota/outage: degrade, don't fail the run
        import logging

        logging.getLogger("shelf.rag").exception("vector search failed; using lexical fallback")
        return _lexical_search(query, limit, media_type)


def _vector_search(query: str, limit: int, media_type: str | None) -> list[dict[str, Any]]:
    mat, items = _load_matrix()
    if not items:
        return []
    q = np.asarray(get_embedder().embed_query(query), dtype=np.float32)
    qn = np.linalg.norm(q)
    if qn == 0 or q.shape[0] != mat.shape[1]:
        return []
    sims = mat @ (q / qn)
    order = np.argsort(-sims)
    out: list[dict[str, Any]] = []
    for idx in order:
        it = items[int(idx)]
        if media_type and it["type"] != media_type:
            continue
        out.append({**it, "similarity": round(float(sims[idx]), 4)})
        if len(out) >= limit:
            break
    return out
