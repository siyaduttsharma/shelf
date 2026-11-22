"""SHELF FastAPI app: REST + WebSocket streaming + the built React SPA."""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, db, rag
from .mcp_context import MCPLocalContextClient
from .pipeline import recommend_stream
from .schemas import LogMediaRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("shelf")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Render's free tier has an ephemeral filesystem: after a cold start shelf.db
    # (and the generated MCP bookmarks DB) may be gone. Re-seed from the
    # committed seed data + cached cover art so the demo library is always there.
    from scripts.seed_data import build_local_context, seed  # type: ignore

    db_missing = not config.DB_PATH.exists()
    db.init_db()
    if db_missing or db.count_items() == 0:
        log.info("Cold start (%s): seeding demo library", "no shelf.db" if db_missing else "empty library")
        seed(resolve_covers=False, embed=False)
    elif not (config.LOCAL_CONTEXT_DIR / "local_bookmarks.db").exists():
        log.info("Cold start: rebuilding local_bookmarks.db for MCP")
        build_local_context()
    try:  # embed in the background so the port binds fast on Render
        asyncio.get_running_loop().run_in_executor(None, rag.ensure_embeddings)
    except Exception:  # noqa: BLE001
        log.exception("embedding warm-up failed")
    yield


app = FastAPI(title="SHELF", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return {"ok": True, "mode": "gemini" if config.llm_enabled() else "offline-demo",
            "movie_verifier": "TMDB" if config.TMDB_API_KEY else "Wikipedia"}


@app.get("/api/library")
def library(type: str | None = Query(None, pattern="^(movie|podcast|article)$")):
    items = db.list_items(type)
    return {"count": len(items), "items": items}


@app.post("/api/library/log", status_code=201)
async def log_media(req: LogMediaRequest):
    item = req.model_dump()
    existing = db.find_item(item["title"], item["type"])
    if existing:  # idempotent: the browser re-syncs its local log after server restarts
        return existing
    item_id = db.insert_item(item)
    try:
        await asyncio.to_thread(rag.embed_new_item, item_id, item)
    except Exception:  # noqa: BLE001 - item is saved; it will be embedded on next warm-up
        log.exception("embedding new item failed")
    return db.get_item(item_id)


@app.get("/api/library/search")
async def search(q: str, limit: int = 5):
    return {"query": q, "results": await asyncio.to_thread(rag.search_history, q, limit)}


@app.get("/api/eval-summary")
def eval_summary(limit: int = 50):
    return db.eval_summary(limit)


@app.get("/api/mcp/status")
def mcp_status():
    return MCPLocalContextClient().status()


@app.websocket("/ws/recommend")
async def ws_recommend(ws: WebSocket):
    """Client sends {"prompt": "...", "count": 3}; server streams typed JSON events."""
    await ws.accept()
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
                prompt = str(msg.get("prompt", "")).strip()
                count = max(1, min(int(msg.get("count", config.DEFAULT_REC_COUNT)), 6))
            except (ValueError, TypeError):
                await ws.send_json({"type": "error", "content": "Send JSON: {\"prompt\": \"...\"}"})
                continue
            if not prompt:
                await ws.send_json({"type": "error", "content": "Prompt is empty"})
                continue
            async for event in recommend_stream(prompt, count):
                await ws.send_json(event)
    except WebSocketDisconnect:
        pass


# ---------------------------------------------------------------- SPA
if (config.STATIC_DIR / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=config.STATIC_DIR / "assets"), name="assets")

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def spa(path: str):
        if path.startswith(("api/", "ws/")):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        f = (config.STATIC_DIR / path).resolve()
        if path and f.is_file() and config.STATIC_DIR.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(config.STATIC_DIR / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def root():
        return {"detail": "Frontend not built. Run ./build.sh or `npm run dev` in frontend/."}
