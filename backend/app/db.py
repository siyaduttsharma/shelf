"""SQLite persistence for the single-user library and the guardrail eval log.

Embeddings are stored as raw float32 BLOBs next to each row, so the "vector
store" is just this file plus NumPy: no server, no extra RAM.
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import numpy as np

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS media_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    creator      TEXT NOT NULL,
    type         TEXT NOT NULL CHECK (type IN ('movie','podcast','article')),
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    notes        TEXT DEFAULT '',
    consumed_at  TEXT NOT NULL,
    cover_url    TEXT DEFAULT '',
    embedding    BLOB,
    embedding_model TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_media_type ON media_items(type);

CREATE TABLE IF NOT EXISTS eval_runs (
    run_id       TEXT PRIMARY KEY,
    prompt       TEXT NOT NULL,
    mode         TEXT NOT NULL,
    started_at   REAL NOT NULL,
    total_ms     REAL DEFAULT 0,
    guardrail_ms REAL DEFAULT 0,
    delivered    INTEGER DEFAULT 0,
    intercepted  INTEGER DEFAULT 0,
    attempts     INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS eval_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL,
    attempt         INTEGER NOT NULL,
    title           TEXT,
    creator         TEXT,
    type            TEXT,
    guardrail_score REAL NOT NULL,
    layer1          REAL NOT NULL,
    layer2          REAL NOT NULL,
    layer3          REAL NOT NULL,
    passed          INTEGER NOT NULL,
    verified_source TEXT,
    verification_id TEXT,
    reasons         TEXT,
    latency_ms      REAL,
    created_at      REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_eval_run ON eval_log(run_id);
"""

MEDIA_COLUMNS = ("id", "title", "creator", "type", "rating", "notes", "consumed_at", "cover_url")


def _connect(path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or config.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def get_conn(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = _connect(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(path: Path | None = None) -> None:
    with get_conn(path) as conn:
        conn.executescript(SCHEMA)


# ---------------------------------------------------------------- media items
def _row_to_item(row: sqlite3.Row) -> dict[str, Any]:
    return {k: row[k] for k in MEDIA_COLUMNS}


def list_items(media_type: str | None = None) -> list[dict[str, Any]]:
    sql = f"SELECT {', '.join(MEDIA_COLUMNS)} FROM media_items"
    args: tuple = ()
    if media_type:
        sql += " WHERE type = ?"
        args = (media_type,)
    sql += " ORDER BY consumed_at DESC, id DESC"
    with get_conn() as conn:
        return [_row_to_item(r) for r in conn.execute(sql, args)]


def get_item(item_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            f"SELECT {', '.join(MEDIA_COLUMNS)} FROM media_items WHERE id = ?", (item_id,)
        ).fetchone()
        return _row_to_item(row) if row else None


def find_item(title: str, media_type: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            f"SELECT {', '.join(MEDIA_COLUMNS)} FROM media_items WHERE lower(title) = lower(?) AND type = ?",
            (title.strip(), media_type),
        ).fetchone()
        return _row_to_item(row) if row else None


def insert_item(item: dict[str, Any], embedding: np.ndarray | None = None, model: str = "") -> int:
    blob = embedding.astype(np.float32).tobytes() if embedding is not None else None
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO media_items
               (title, creator, type, rating, notes, consumed_at, cover_url, embedding, embedding_model)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item["title"], item["creator"], item["type"], int(item["rating"]),
                item.get("notes", ""), item["consumed_at"], item.get("cover_url", ""),
                blob, model,
            ),
        )
        return int(cur.lastrowid)


def count_items() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM media_items").fetchone()[0]


def all_embeddings() -> tuple[list[dict[str, Any]], list[bytes | None], list[str]]:
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT {', '.join(MEDIA_COLUMNS)}, embedding, embedding_model FROM media_items"
        ).fetchall()
    return [_row_to_item(r) for r in rows], [r["embedding"] for r in rows], [r["embedding_model"] for r in rows]


def set_embedding(item_id: int, vec: np.ndarray, model: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE media_items SET embedding = ?, embedding_model = ? WHERE id = ?",
            (vec.astype(np.float32).tobytes(), model, item_id),
        )


def library_titles() -> list[tuple[str, str, str]]:
    """(title, creator, type) for every logged item; used by the duplicate check."""
    with get_conn() as conn:
        return [(r[0], r[1], r[2]) for r in conn.execute("SELECT title, creator, type FROM media_items")]


# ------------------------------------------------------------------ eval log
def start_run(run_id: str, prompt: str, mode: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO eval_runs (run_id, prompt, mode, started_at) VALUES (?, ?, ?, ?)",
            (run_id, prompt, mode, time.time()),
        )


def finish_run(run_id: str, *, total_ms: float, guardrail_ms: float, delivered: int,
               intercepted: int, attempts: int) -> None:
    with get_conn() as conn:
        conn.execute(
            """UPDATE eval_runs SET total_ms=?, guardrail_ms=?, delivered=?, intercepted=?, attempts=?
               WHERE run_id=?""",
            (total_ms, guardrail_ms, delivered, intercepted, attempts, run_id),
        )


def log_eval(run_id: str, attempt: int, result: dict[str, Any]) -> None:
    rec = result.get("candidate") or {}
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO eval_log (run_id, attempt, title, creator, type, guardrail_score,
               layer1, layer2, layer3, passed, verified_source, verification_id, reasons,
               latency_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                run_id, attempt, rec.get("title"), rec.get("creator"), rec.get("type"),
                result["guardrail_score"], result["layers"]["schema_duplicate_constraint"]["score"],
                result["layers"]["existence"]["score"], result["layers"]["groundedness"]["score"],
                int(result["passed"]), result.get("verified_source"), result.get("verification_id"),
                json.dumps(result.get("reasons", [])), result.get("latency_ms"), time.time(),
            ),
        )


def eval_summary(limit: int = 50) -> dict[str, Any]:
    with get_conn() as conn:
        agg = conn.execute(
            """SELECT COUNT(*) n, COALESCE(SUM(passed),0) passed, COALESCE(AVG(guardrail_score),0) avg_score,
                      COALESCE(AVG(layer1),0) l1, COALESCE(AVG(layer2),0) l2, COALESCE(AVG(layer3),0) l3
               FROM eval_log"""
        ).fetchone()
        runs = conn.execute(
            "SELECT COUNT(*) n, COALESCE(AVG(total_ms),0) total, COALESCE(AVG(guardrail_ms),0) guard FROM eval_runs"
        ).fetchone()
        recent = conn.execute(
            """SELECT l.*, r.prompt FROM eval_log l LEFT JOIN eval_runs r ON r.run_id = l.run_id
               ORDER BY l.id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    n = agg["n"]
    return {
        "candidates_scored": n,
        "delivered": agg["passed"],
        "intercepted": n - agg["passed"],
        "pass_rate": round(agg["passed"] / n, 3) if n else 0.0,
        "avg_guardrail_score": round(agg["avg_score"], 3),
        "avg_layer_scores": {
            "schema_duplicate_constraint": round(agg["l1"], 3),
            "existence": round(agg["l2"], 3),
            "groundedness": round(agg["l3"], 3),
        },
        "runs": runs["n"],
        "avg_run_latency_ms": round(runs["total"], 1),
        "avg_guardrail_latency_ms": round(runs["guard"], 1),
        "recent": [
            {
                "run_id": r["run_id"], "prompt": r["prompt"], "attempt": r["attempt"],
                "title": r["title"], "creator": r["creator"], "type": r["type"],
                "guardrail_score": round(r["guardrail_score"], 3),
                "layers": {"l1": r["layer1"], "l2": r["layer2"], "l3": r["layer3"]},
                "passed": bool(r["passed"]), "verified_source": r["verified_source"],
                "verification_id": r["verification_id"], "reasons": json.loads(r["reasons"] or "[]"),
                "latency_ms": r["latency_ms"], "created_at": r["created_at"],
            }
            for r in recent
        ],
    }
