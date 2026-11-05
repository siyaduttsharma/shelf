"""Client-side MCP: scoped, read-only access to local user context.

This follows the Model Context Protocol message shapes (JSON-RPC 2.0 with
`initialize`, `resources/list`, `resources/read`, `tools/list`, `tools/call`)
over an in-process transport. That keeps the 512 MB Render instance free of a
second server process while preserving the MCP contract: the agent only ever
talks to the client, the client only sees what the server's scope exposes.

Scope (and the only things the server will ever open):
  * local_bookmarks_db      -> local_context/local_bookmarks.db (SQLite, opened mode=ro)
  * audio_notes_directory   -> local_context/audio_notes/*.txt (voice-memo transcripts)
  * reading_list.json       -> local_context/reading_list.json
"""
from __future__ import annotations

import json
import sqlite3
from itertools import count
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz

from . import config

PROTOCOL_VERSION = "2025-06-18"
MAX_FILE_BYTES = 64_000


class ScopeError(PermissionError):
    pass


class LocalContextServer:
    """The 'server' half. Read-only and confined to its root directory."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or config.LOCAL_CONTEXT_DIR).resolve()
        self.resources = {
            "mcp://local/local_bookmarks_db": ("local_bookmarks_db", self.root / "local_bookmarks.db"),
            "mcp://local/audio_notes_directory": ("audio_notes_directory", self.root / "audio_notes"),
            "mcp://local/reading_list.json": ("reading_list.json", self.root / "reading_list.json"),
        }

    # -- scope enforcement -------------------------------------------------
    def _scoped(self, path: Path) -> Path:
        p = path.resolve()
        if p != self.root and self.root not in p.parents:
            raise ScopeError(f"{path} is outside the MCP scope")
        return p

    # -- readers (all read-only) ------------------------------------------
    def _read_bookmarks(self, path: Path) -> list[dict[str, Any]]:
        p = self._scoped(path)
        if not p.exists():
            return []
        conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT title, creator, type, url, note, saved_at FROM bookmarks ORDER BY saved_at DESC"
            ).fetchall()
        finally:
            conn.close()
        return [dict(r) | {"source": "local_bookmarks_db"} for r in rows]

    def _read_audio_notes(self, path: Path) -> list[dict[str, Any]]:
        d = self._scoped(path)
        if not d.is_dir():
            return []
        out = []
        for f in sorted(d.glob("*.txt")):
            f = self._scoped(f)
            text = f.read_bytes()[:MAX_FILE_BYTES].decode("utf-8", "replace")
            out.append({"file": f.name, "text": text.strip(), "source": "audio_notes_directory"})
        return out

    def _read_reading_list(self, path: Path) -> list[dict[str, Any]]:
        p = self._scoped(path)
        if not p.exists():
            return []
        data = json.loads(p.read_bytes()[:MAX_FILE_BYTES])
        return [dict(x) | {"source": "reading_list.json"} for x in data]

    def _read(self, uri: str) -> list[dict[str, Any]]:
        if uri not in self.resources:
            raise ScopeError(f"Unknown or out-of-scope resource: {uri}")
        name, path = self.resources[uri]
        return {
            "local_bookmarks_db": self._read_bookmarks,
            "audio_notes_directory": self._read_audio_notes,
            "reading_list.json": self._read_reading_list,
        }[name](path)

    def _search(self, query: str, limit: int) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for uri in self.resources:
            entries.extend(self._read(uri))
        q = query.lower()
        scored = []
        for e in entries:
            hay = " ".join(str(v) for k, v in e.items() if k != "source").lower()
            score = max(fuzz.partial_token_set_ratio(q, hay), fuzz.token_set_ratio(q, hay))
            scored.append((score, e))
        scored.sort(key=lambda x: -x[0])
        return [e | {"match": round(s / 100, 2)} for s, e in scored[:limit]]

    # -- JSON-RPC dispatch -------------------------------------------------
    def handle(self, msg: dict[str, Any]) -> dict[str, Any]:
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        try:
            if method == "initialize":
                result: Any = {
                    "protocolVersion": PROTOCOL_VERSION,
                    "serverInfo": {"name": "shelf-local-context", "version": "1.0"},
                    "capabilities": {"resources": {"subscribe": False}, "tools": {}},
                }
            elif method == "resources/list":
                result = {"resources": [
                    {"uri": u, "name": n, "mimeType": "application/json"} for u, (n, _) in self.resources.items()
                ]}
            elif method == "resources/read":
                uri = params["uri"]
                result = {"contents": [{"uri": uri, "mimeType": "application/json",
                                         "text": json.dumps(self._read(uri))}]}
            elif method == "tools/list":
                result = {"tools": [{
                    "name": "search_local_context",
                    "description": "Fuzzy search over bookmarks, audio notes and the reading list (read-only).",
                    "inputSchema": {"type": "object", "properties": {
                        "query": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]},
                }]}
            elif method == "tools/call" and params.get("name") == "search_local_context":
                args = params.get("arguments") or {}
                hits = self._search(str(args.get("query", "")), int(args.get("limit", 5)))
                result = {"content": [{"type": "text", "text": json.dumps(hits)}], "isError": False}
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
            return {"jsonrpc": "2.0", "id": mid, "result": result}
        except ScopeError as e:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": str(e)}}
        except Exception as e:  # noqa: BLE001 - surface as protocol error, never crash the agent
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}


class MCPLocalContextClient:
    """The 'client' half the agent's `mcp_local_context` tool uses."""

    def __init__(self, server: LocalContextServer | None = None) -> None:
        self._server = server or LocalContextServer()
        self._ids = count(1)
        self.server_info = self._call("initialize", {"protocolVersion": PROTOCOL_VERSION,
                                                     "clientInfo": {"name": "shelf-agent", "version": "1.0"}})

    def _call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        resp = self._server.handle({"jsonrpc": "2.0", "id": next(self._ids), "method": method, "params": params or {}})
        if "error" in resp:
            raise RuntimeError(resp["error"]["message"])
        return resp["result"]

    def list_resources(self) -> list[dict[str, Any]]:
        return self._call("resources/list")["resources"]

    def read_resource(self, uri: str) -> list[dict[str, Any]]:
        return json.loads(self._call("resources/read", {"uri": uri})["contents"][0]["text"])

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        res = self._call("tools/call", {"name": "search_local_context", "arguments": {"query": query, "limit": limit}})
        return json.loads(res["content"][0]["text"])

    def status(self) -> dict[str, Any]:
        try:
            res = self.list_resources()
            return {"connected": True, "server": self.server_info["serverInfo"]["name"],
                    "resources": [r["name"] for r in res]}
        except Exception as e:  # noqa: BLE001
            return {"connected": False, "error": str(e)}
