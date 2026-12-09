# SHELF

A single-user, local-first media recommender for movies, podcasts and articles.
SHELF retrieves from your own logged library (RAG) and your local context (MCP),
orchestrates Gemini through LangChain, and runs **every recommendation through a
3-layer guardrail gate** before it reaches you. Results stream over a WebSocket into a
React + Tailwind editorial journal UI.

> If the agent invents a title, the guardrail catches it, logs it, and sends it back
> to the agent with the exact failure reason. You only ever see verified items.

---

## Architecture

```mermaid
flowchart LR
    subgraph Browser["React + Tailwind (Vite build, served by FastAPI)"]
        UI[SHELF journal UI]
    end

    subgraph Server["FastAPI · single Render web service"]
        WS["/ws/recommend<br/>WebSocket stream"]
        REST["/api/library · /api/library/log<br/>/api/eval-summary"]
        PIPE[pipeline.py<br/>run loop + auto-retry]
        AGENT[agent.py<br/>LangChain tool-calling loop<br/>ChatGoogleGenerativeAI]
        GATE[eval_harness.py<br/>3-layer guardrail gate]
        RAG[rag.py<br/>Gemini embeddings +<br/>NumPy cosine]
        MCP[mcp_context.py<br/>MCP client ⇄ scoped<br/>read-only server]
        DB[(shelf.db<br/>SQLite: items, vectors,<br/>eval log)]
    end

    subgraph Local["local_context/ (read-only scope)"]
        BM[(local_bookmarks.db)]
        AN[audio_notes/*.txt]
        RL[reading_list.json]
    end

    subgraph Live["Live verification sources"]
        APPLE[Apple Podcasts Search API]
        TMDB[TMDB API<br/>or Wikipedia fallback]
        HEAD[HTTP HEAD 200]
    end

    UI <-->|JSON events| WS
    UI -->|fetch| REST
    WS --> PIPE --> AGENT
    AGENT -->|tool: rag_history_search| RAG --> DB
    AGENT -->|tool: mcp_local_context| MCP --> BM & AN & RL
    AGENT -->|Pydantic RecommendationList| PIPE
    PIPE --> GATE
    GATE -->|podcast| APPLE
    GATE -->|movie| TMDB
    GATE -->|article| HEAD
    GATE -->|score < 0.85 + reasons| PIPE
    GATE -->|logs every candidate| DB
    REST --> DB
```

### Request flow

1. The browser sends `{"prompt": "...", "count": 3}` over `/ws/recommend`.
2. `parse_constraints` pulls hard constraints out of the prompt (`under 45 minutes`, `podcasts`).
3. The **LangChain agent** (`ChatGoogleGenerativeAI.bind_tools`) runs a tool-calling loop:
   * `rag_history_search` embeds the query with Gemini and ranks the library by cosine similarity.
   * `mcp_local_context` sends MCP `tools/call` JSON-RPC to the local-context server, which can only
     read `local_bookmarks_db`, `audio_notes_directory` and `reading_list.json`.
4. `with_structured_output(RecommendationList)` returns Pydantic objects:
   `title, creator, type, duration, reasoning, cover_url` (+ `url` for articles).
5. Each candidate goes through the **guardrail gate** in parallel. Passing items stream out
   immediately. Failures emit an `eval_alert` and go back to the agent with their reasons
   (max 2 retries).
6. A `done` event summarises the run. Every candidate is stored in `eval_log`.

### Why the vector store is just SQLite + NumPy

Render's free tier has 512 MB of RAM. Each item's Gemini embedding is stored as a float32 BLOB
in `media_items.embedding`. At query time the matrix (~80 × 3072 ≈ 1 MB) is L2-normalised once,
cached, and searched with one matrix-vector product. There's no vector DB, no PyTorch and no
`sentence-transformers`. Rows are re-embedded automatically when the embedding model changes.

---

## The 3-layer guardrail

```
guardrail_score = 0.30·L1 + 0.50·L2 + 0.20·L3        deliver only if ≥ 0.85
```

| Layer | Weight | What it checks | Score |
|---|---|---|---|
| **L1 Schema · duplicate · constraint** | 0.30 | Pydantic validation; `rapidfuzz` token-sort ≥ 90 against every title in `shelf.db` (and items already delivered this session); hard constraints such as type and `runtime < 45m` | 1.0 if every check passes, else 0.0 |
| **L2 Live existence (anti-hallucination)** | 0.50 | Podcasts → Apple Podcasts Search API · Movies → TMDB (`TMDB_API_KEY`) or Wikipedia fallback · Articles → `HEAD` 200, plus an `og:title` match | Title similarity × creator factor (0–1) |
| **L3 Reasoning groundedness** | 0.20 | Does the reasoning cite, by title, an item the RAG/MCP tools actually returned? | `partial_ratio` ≥ 0.85, else 0 |

What the weights mean in practice:

* **Invented title** → L2 = 0 → score ≤ **0.50** → intercepted.
* **Duplicate or broken constraint** → L1 = 0 → score ≤ **0.70** → intercepted.
* **Real title, ungrounded reasoning** → score **0.80** → intercepted.
* **Real title, wrong director** → L2 × 0.5 → intercepted. Podcast creator mismatches only
  get a softer × 0.8, because Apple often lists the network instead of the host.
* Title matching is **asymmetric**. A short claimed title inside the real one
  ("Hardcore History" → "Dan Carlin's Hardcore History") passes. A claimed title that adds
  words ("Signal & Noise: The Cartographers' Hour" vs the real "Signal & Noise") does not,
  because invented subtitles are a common hallucination pattern.
* Artwork is taken from the verifying source and never from the model.

---

## Running locally

```bash
# backend
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cp .env.example .env   # add GEMINI_API_KEY (and optionally TMDB_API_KEY), then export them
cd backend
python -m scripts.seed_data --resolve-covers
uvicorn app.main:app --reload --port 8000
```

```bash
# frontend (separate shell). Vite proxies /api and /ws to :8000
cd frontend && npm install && npm run dev   # http://localhost:5173
```

**Offline demo mode.** With no `GEMINI_API_KEY`, SHELF still runs end to end. A feature-hashing
embedder replaces Gemini embeddings, and `OfflineCatalogPlanner` replaces Gemini. It drives the
same LangChain tools over a curated catalog of real titles. For "stress test" prompts it
deliberately adds one clearly labelled fabricated title from `data/demo_decoys.json`, so the
guardrail has something real to intercept. The top bar shows which mode is active.

### Tests and the eval suite

```bash
cd backend
pytest -q                                  # guardrail + verifier + MCP scope tests (mocked HTTP)
python -m scripts.run_eval_suite           # 25 prompts + 9 red-team probes -> eval_report.json
python -m scripts.run_eval_suite --min-pass 0.8 --min-catch 1.0   # non-zero exit below threshold
```

`eval_report.json` includes the pass rate, average guardrail score, **hallucination catch rate**
(share of known fabrications intercepted), retries used, and latency overhead (guardrail ms as a
share of total).

---

## API (Postman)

Base URL: `http://localhost:8000` (or your Render URL).

| Method | Path | Body / params |
|---|---|---|
| GET | `/api/health` | – |
| GET | `/api/library` | `?type=movie\|podcast\|article` |
| POST | `/api/library/log` | `{"title":"Primer","creator":"Shane Carruth","type":"movie","rating":4,"notes":"..."}` |
| GET | `/api/library/search` | `?q=slow sci-fi&limit=5` |
| GET | `/api/eval-summary` | `?limit=50` |
| GET | `/api/mcp/status` | – |
| WS | `/ws/recommend` | send `{"prompt":"History podcasts under 45 minutes","count":3}` |

In Postman: **New → WebSocket**, connect to `ws://localhost:8000/ws/recommend`, then send the JSON
message. You will receive:

```json
{"type": "status", "content": "Searching library & scoped MCP context..."}
{"type": "eval_alert", "content": "Intercepted 1 unverified title — auto-replacing...", "intercepted": [...]}
{"type": "recommendation", "data": {...}, "guardrail_score": 0.96, "verified_source": "Apple Podcasts"}
{"type": "done", "summary": {"delivered": 3, "intercepted": 1, "attempts": 2, ...}}
```

---

## Deploying to Render (free tier)

1. Push this repo to GitHub.
2. In Render: **New → Blueprint** and select the repo. `render.yaml` defines one free web service.
3. Set `GEMINI_API_KEY` (and optionally `TMDB_API_KEY`) when prompted.
4. `build.sh` installs Python deps, builds the React app, copies `frontend/dist` to
   `backend/static/`, and seeds SQLite, resolving real cover art where it can. The start command
   runs Uvicorn on `$PORT`, and FastAPI serves the SPA, REST and WebSocket from one origin.

Notes: the free tier sleeps when idle and its disk is ephemeral, so the seeded library is rebuilt
on each deploy, and media logged through the UI lasts until the next restart. Add a Render Disk
and set `SHELF_DB_PATH` to keep it.

---

## Layout

```
backend/
  app/            config · db · rag · mcp_context · agent · verifiers · eval_harness · pipeline · main
  scripts/        seed_data.py · run_eval_suite.py
  data/           covers.json · candidate_catalog.json (offline mode) · demo_decoys.json
  local_context/  audio_notes/ · reading_list.json · (local_bookmarks.db, generated)
  tests/
frontend/         Vite + React + TS + Tailwind (Sanzo Wada #218 Plum & Celadon)
scripts/          generate_explainer_pdf.py (writes to private_docs/, which git ignores)
build.sh · render.yaml
```
