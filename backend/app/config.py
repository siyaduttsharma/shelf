"""Central configuration. Everything is read from environment variables so the
same code runs locally, in the eval suite, and on Render."""
from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
STATIC_DIR = BACKEND_DIR / "static"
LOCAL_CONTEXT_DIR = BACKEND_DIR / "local_context"

DB_PATH = Path(os.getenv("SHELF_DB_PATH", BACKEND_DIR / "shelf.db"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "models/gemini-embedding-001")
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")

# Guardrail gate
PASS_THRESHOLD = float(os.getenv("SHELF_PASS_THRESHOLD", "0.85"))
MAX_RETRIES = int(os.getenv("SHELF_MAX_RETRIES", "2"))
DEFAULT_REC_COUNT = int(os.getenv("SHELF_REC_COUNT", "3"))
HTTP_TIMEOUT = float(os.getenv("SHELF_HTTP_TIMEOUT", "8"))

# Outbound client name. Wikimedia's policy rejects clients without a contact URL,
# so include the app's own public URL (Render sets RENDER_EXTERNAL_URL).
_APP_URL = os.getenv("SHELF_PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "local demo"
USER_AGENT = os.getenv("SHELF_USER_AGENT") or f"SHELF/1.0 ({_APP_URL}; personal media recommender) httpx"


def llm_enabled() -> bool:
    """True when a Gemini key is configured. Without one SHELF runs in an
    explicit offline demo mode (hash embeddings + catalog planner)."""
    return bool(GEMINI_API_KEY) and os.getenv("SHELF_OFFLINE", "") != "1"
