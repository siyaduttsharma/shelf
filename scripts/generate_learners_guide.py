"""Generate private_docs/shelf_learners_guide.pdf: what SHELF does, the concepts
behind it, every major design decision with its trade-offs, and the real bugs
found while building and deploying it.

    pip install fpdf2
    python scripts/generate_learners_guide.py

private_docs/ is git-ignored: this PDF is for you, not for GitHub.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_explainer_pdf import CANVAS, FOREST, LINEN, PLUM, RUST, SAGE, Doc, clean  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "private_docs" / "shelf_learners_guide.pdf"
OCHRE = (200, 141, 52)


class Guide(Doc):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Times", "I", 9)
        self.set_text_color(*PLUM)
        self.cell(0, 8, "SHELF - a learner's guide", align="L")
        self.set_draw_color(*SAGE)
        self.line(self.l_margin, 18, self.w - self.r_margin, 18)
        self.ln(12)

    def part(self, number: str, title: str, blurb: str):
        """Full-bleed section opener."""
        self.add_page()
        self.set_fill_color(*CANVAS)
        self.rect(0, 0, self.w, self.h, "F")
        self.set_y(95)
        self.set_font("Courier", "", 11)
        self.set_text_color(*RUST)
        self.cell(0, 8, f"PART {number}", align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Times", "", 34)
        self.set_text_color(*PLUM)
        self.multi_cell(0, 14, clean(title), align="C")
        self.ln(4)
        self.set_font("Times", "I", 13)
        self.multi_cell(0, 7, clean(blurb), align="C")

    def concept(self, title: str, what: str, analogy: str, in_shelf: str, where: str, check: str):
        """One concept card: definition, analogy, how SHELF uses it, code pointer, self-check."""
        if self.get_y() > self.h - 90:
            self.add_page()
        self.h2(title)
        self.p(what)
        self.callout("Analogy: " + analogy)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*FOREST)
        self.cell(0, 5.6, "In SHELF", new_x="LMARGIN", new_y="NEXT")
        self.p(in_shelf)
        self.set_font("Courier", "", 8.5)
        self.set_text_color(110, 90, 105)
        self.multi_cell(0, 4.6, clean("Code: " + where))
        self.ln(1.5)
        self.set_font("Helvetica", "I", 9.5)
        self.set_text_color(*RUST)
        self.multi_cell(0, 5, clean("Check yourself: " + check))
        self.ln(5)

    def decision(self, title: str, chose: str, alternatives: str, why: str, cost: str, switch_when: str):
        if self.get_y() > self.h - 80:
            self.add_page()
        self.h2(title)
        self.table([
            ("", ""),
            ("Chose", chose),
            ("Alternatives", alternatives),
            ("Why", why),
            ("What it costs", cost),
            ("Switch when", switch_when),
        ][1:], [32, 138])

    def story(self, title: str, symptom: str, cause: str, fix: str, lesson: str):
        if self.get_y() > self.h - 75:
            self.add_page()
        self.h2(title)
        for label, text, color in (("Symptom", symptom, PLUM), ("Root cause", cause, PLUM),
                                   ("Fix", fix, FOREST), ("Lesson", lesson, RUST)):
            self.set_font("Helvetica", "B", 9.5)
            self.set_text_color(*color)
            self.cell(26, 5.4, label)
            self.set_font("Helvetica", "", 10)
            self.set_text_color(40, 30, 38)
            self.multi_cell(0, 5.4, clean(text))
            self.ln(0.6)
        self.ln(3)

    def box(self, x: float, y: float, w: float, h: float, title: str, sub: str = "", fill=LINEN, ink=PLUM):
        self.set_fill_color(*fill)
        self.set_draw_color(*SAGE)
        self.rect(x, y, w, h, "DF")
        self.set_xy(x + 1.5, y + 2)
        self.set_font("Helvetica", "B", 8.5)
        self.set_text_color(*ink)
        self.multi_cell(w - 3, 4, clean(title), align="C")
        if sub:
            self.set_x(x + 1.5)
            self.set_font("Courier", "", 7)
            self.multi_cell(w - 3, 3.4, clean(sub), align="C")

    def arrow(self, x1: float, y1: float, x2: float, y2: float, label: str = "", color=RUST):
        self.set_draw_color(*color)
        self.set_line_width(0.5)
        self.line(x1, y1, x2, y2)
        # arrowhead
        import math

        ang = math.atan2(y2 - y1, x2 - x1)
        for d in (2.6, -2.6):
            self.line(x2, y2, x2 - 2.6 * math.cos(ang + d / 6), y2 - 2.6 * math.sin(ang + d / 6))
        self.set_line_width(0.2)
        if label:
            self.set_font("Courier", "", 6.8)
            self.set_text_color(*color)
            self.set_xy((x1 + x2) / 2 + 1, (y1 + y2) / 2 - 3)
            self.cell(0, 3, clean(label))


# ===================================================================== content
def cover(pdf: Guide):
    pdf.add_page()
    pdf.set_fill_color(*CANVAS)
    pdf.rect(0, 0, pdf.w, pdf.h, "F")
    pdf.set_y(62)
    pdf.set_font("Times", "", 54)
    pdf.set_text_color(*PLUM)
    pdf.cell(0, 20, "S H E L F", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Times", "I", 18)
    pdf.cell(0, 10, "A learner's guide", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*RUST)
    pdf.set_line_width(1)
    pdf.line(pdf.w / 2 - 15, 104, pdf.w / 2 + 15, 104)
    pdf.set_line_width(0.2)
    pdf.set_y(114)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(70, 50, 65)
    pdf.multi_cell(0, 6.5, clean(
        "What the app does, the ideas it is built from, every big decision\n"
        "and what it traded away, and the real bugs found along the way."), align="C")
    pdf.set_y(150)
    pdf.set_font("Courier", "", 9)
    pdf.multi_cell(0, 5.5, clean(
        "embeddings - cosine similarity - RAG - tool-calling agents - LangChain\n"
        "structured output - MCP - hallucination guardrails - evals - WebSockets\n"
        "SQLite - ephemeral filesystems - local-first - fail-closed design"), align="C")
    pdf.set_y(-42)
    pdf.set_font("Times", "I", 10)
    pdf.multi_cell(0, 5.5, clean("Live app: https://shelf-1zsf.onrender.com\n"
                                 "Private - private_docs/ is git-ignored and never committed"), align="C")


def how_to_read(pdf: Guide):
    pdf.add_page()
    pdf.h1("How to use this guide")
    pdf.p("You built SHELF quickly, with a lot of moving parts. This guide slows it down. Read it in order "
          "the first time; afterwards each part stands alone.")
    pdf.table([
        ("Part", "What you get", "Read it when"),
        ("1. What SHELF does", "The app from the user's seat, then the ten steps behind one click.", "You need to explain it in one minute."),
        ("2. Concepts", "Fifteen ideas, each with a plain definition, an analogy, where it lives in the code and a self-check.", "A word in an interview makes you nervous."),
        ("3. Decisions", "Sixteen choices: what was picked, the alternatives, why, what it costs, when to switch.", "Someone asks 'why didn't you just use X?'"),
        ("4. Bug stories", "Eleven real problems from building and deploying, with root causes.", "You want concrete stories, not theory."),
        ("5. Limits & next", "What SHELF does not do yet, honestly.", "Before anyone else finds the gaps."),
        ("6. Practice", "Quiz with answers, glossary, a 2-minute walkthrough, a file map.", "The night before you demo."),
    ], [38, 82, 50])
    pdf.callout("The single sentence to remember: SHELF is a recommender that is not allowed to make things up. "
                "An AI suggests, a deterministic inspector verifies against the real world, and only what passes "
                "reaches you.", RUST)


# --------------------------------------------------------------- part 1
def part1(pdf: Guide):
    pdf.part("1", "What SHELF does", "From the user's seat, then under the hood.")

    pdf.add_page()
    pdf.h1("From the user's seat")
    pdf.bullets([
        "Left column - My Library: 80 seeded movies, podcasts and articles, each with a rating, notes and cover art. "
        "The shape tells you the medium: tall posters for films, squares for podcasts, wide thumbnails for articles.",
        "'+ Log Media' adds something you watched, heard or read. It becomes part of what the AI knows about you.",
        "The prompt box: ask in plain English ('a silly Bollywood movie for easy viewing'). The demo links fill it in for you.",
        "Results stream in one by one. Each card says why it was picked and carries a green line such as "
        "'Verified - Wikipedia' with an ID and a guardrail score.",
        "If the AI proposed something fake, you see it struck through in rust with the reason, and a replacement arrives.",
        "'Eval Log' (top right) opens the scorecard: every candidate ever scored, layer by layer.",
        "'Local Context: Connected (MCP)' means the AI may also read your bookmarks, voice-memo notes and reading list - read-only.",
    ])
    pdf.h2("What happens when you press Recommend")
    steps = [
        ("1", "Browser -> server", "The page sends {prompt, count: 3} over an open WebSocket to /ws/recommend."),
        ("2", "Read the constraints", "parse_constraints() turns 'under two hours' into max_minutes=120 and 'movie' into types=[movie]."),
        ("3", "Agent starts", "LangChain sends Gemini (gemini-3.5-flash-lite) the system rules, your request and two tools it may call."),
        ("4", "Retrieval (RAG)", "Gemini calls rag_history_search; SHELF embeds the query and returns your most similar logged items."),
        ("5", "Local context (MCP)", "Gemini calls mcp_local_context; the MCP client asks the scoped server to search bookmarks, notes, reading list."),
        ("6", "Structured answer", "Gemini returns a RecommendationList that must match the Pydantic schema."),
        ("7", "Guardrail", "Each candidate is scored in parallel: L1 rules, L2 live existence lookup, L3 grounded reasoning."),
        ("8", "Stream", "Passing cards (score >= 0.85) are sent immediately. Failures trigger an eval_alert."),
        ("9", "Auto-retry", "Failures go back to the agent with exact reasons; up to 2 retries fill the gaps."),
        ("10", "Done", "A summary event; every candidate is written to the eval_log table for the scorecard."),
    ]
    pdf.table([("#", "Step", "What happens")] + steps, [9, 40, 121])

    # diagram
    pdf.add_page()
    pdf.h1("The picture")
    y0 = pdf.get_y() + 2
    L = pdf.l_margin
    pdf.box(L, y0, 38, 18, "Browser", "React + Tailwind")
    pdf.box(L + 55, y0, 45, 18, "FastAPI", "/ws/recommend + REST")
    pdf.box(L + 117, y0, 53, 18, "pipeline.py", "run loop + auto-retry")
    pdf.arrow(L + 38, y0 + 9, L + 55, y0 + 9, "JSON")
    pdf.arrow(L + 100, y0 + 9, L + 117, y0 + 9)

    y1 = y0 + 36
    pdf.box(L + 117, y1, 53, 20, "LangChain agent", "Gemini 3.5 Flash-Lite\nbind_tools + structured out")
    pdf.arrow(L + 143, y0 + 18, L + 143, y1, "propose")
    pdf.box(L + 55, y1 - 4, 45, 14, "rag_history_search", "tool 1")
    pdf.box(L + 55, y1 + 13, 45, 14, "mcp_local_context", "tool 2")
    pdf.arrow(L + 117, y1 + 5, L + 100, y1 + 3)
    pdf.arrow(L + 117, y1 + 14, L + 100, y1 + 20)

    y2 = y1 + 40
    pdf.box(L, y2 - 14, 45, 18, "rag.py", "Gemini embeddings\nNumPy cosine")
    pdf.box(L, y2 + 8, 45, 18, "shelf.db (SQLite)", "items, vectors, eval_log")
    pdf.arrow(L + 55, y1 + 3, L + 45, y2 - 6)
    pdf.arrow(L + 22, y2 + 4, L + 22, y2 + 8)
    pdf.box(L + 55, y2 + 8, 45, 22, "MCP server (scoped)", "bookmarks.db (ro)\naudio_notes/*.txt\nreading_list.json")
    pdf.arrow(L + 77, y1 + 27, L + 77, y2 + 8)

    y3 = y1 + 36
    pdf.box(L + 117, y3, 53, 20, "Guardrail gate", "0.30 L1 + 0.50 L2 + 0.20 L3\npass if >= 0.85", fill=CANVAS)
    pdf.arrow(L + 143, y1 + 20, L + 143, y3, "candidates")
    y4 = y3 + 34
    pdf.box(L + 106, y4, 20, 16, "Apple", "podcasts")
    pdf.box(L + 128, y4, 20, 16, "Wikipedia", "movies*")
    pdf.box(L + 150, y4, 20, 16, "HEAD", "articles")
    for x in (L + 116, L + 138, L + 160):
        pdf.arrow(L + 143, y3 + 20, x, y4, color=FOREST)
    pdf.arrow(L + 117, y3 + 6, L + 100, y2 + 20, "log", color=SAGE)
    pdf.set_y(y4 + 24)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(90, 70, 85)
    pdf.multi_cell(0, 4.6, clean(
        "* Movies use TMDB when TMDB_API_KEY is set, otherwise Wikipedia. Rust arrows are the request path; "
        "green arrows are live verification calls. A failing candidate goes back from the gate to the agent "
        "with its reasons (the retry loop lives in pipeline.py)."))
    pdf.ln(4)
    pdf.callout("Everything above runs in ONE free Render web service: FastAPI serves the API, the WebSocket and "
                "the compiled React site from the same address.")


# --------------------------------------------------------------- part 2
def part2(pdf: Guide):
    pdf.part("2", "The concepts", "Fifteen ideas. Each one: what it is, an analogy,\nwhere it lives in SHELF, and a question to test yourself.")
    pdf.add_page()
    pdf.h1("Concepts")

    pdf.concept(
        "2.1  Embeddings (vectors)",
        "An embedding turns text into a long list of numbers (SHELF's Gemini model gives 3,072 of them) such that "
        "texts with similar meaning get similar lists. 'Quiet film about routine' and 'Perfect Days' end up close "
        "together even though they share no words.",
        "a map where every film, podcast and essay has coordinates. Things that feel alike sit near each other.",
        "Every library item is embedded once from its type, title, creator, rating and your notes. Your prompt is "
        "embedded each time you ask. Without a Gemini key a tiny local 'feature hashing' embedder (512 numbers, "
        "word-based) stands in so the app still works.",
        "backend/app/rag.py - GeminiEmbedder, HashEmbedder, item_text()",
        "Why do your personal notes go into the embedded text, not just the title?")

    pdf.concept(
        "2.2  Cosine similarity",
        "A way to compare two vectors by the angle between them: 1.0 means pointing the same way (very similar), "
        "0 means unrelated. SHELF normalises every vector to length 1, so cosine similarity becomes one fast "
        "matrix multiplication across the whole library.",
        "two people pointing at the sky. It doesn't matter how long their arms are, only whether they point at the same star.",
        "search_history() multiplies the library matrix (about 80 x 3072) by the query vector and takes the top 5. "
        "The matrix is cached in memory and rebuilt when you log something new.",
        "backend/app/rag.py - _load_matrix(), _vector_search()",
        "Why normalise vectors once up front instead of on every query?")

    pdf.concept(
        "2.3  RAG - retrieval-augmented generation",
        "Instead of asking a model to answer from its general memory, you first retrieve relevant private facts and "
        "put them in front of it. The model then generates with your data in view.",
        "an open-book exam. The model is the student; RAG decides which pages of your diary are open on the desk.",
        "The model never sees your whole library - only the handful of items most similar to the request, with your "
        "ratings and notes. That's what lets it say 'because you rated Arrival 5/5'.",
        "rag.search_history() exposed to the agent as the rag_history_search tool (agent.py)",
        "What would go wrong if you pasted all 80 items into every prompt instead?")

    pdf.concept(
        "2.4  LLM agents and tool calling",
        "An agent is a model that can decide to call functions ('tools') you describe, read their results, and "
        "continue. The model writes a structured request ('call rag_history_search with query=...'); your code runs "
        "it and sends the result back.",
        "a chef who can shout 'fetch me the spice rack' to a runner, wait, then keep cooking with what arrived.",
        "SHELF gives Gemini two tools and loops up to 4 rounds. If the model skips a tool, SHELF calls it anyway - "
        "grounding is not optional.",
        "agent.py - build_tools(), GeminiRecommendationAgent.propose()",
        "Why does SHELF force both tools to run even if the model doesn't ask?")

    pdf.concept(
        "2.5  LangChain",
        "A library that gives one common interface over many model providers, plus building blocks: tool "
        "definitions (@tool), message types, bind_tools() and with_structured_output().",
        "a universal power adapter: the appliance (your code) stays the same whichever country's socket (model provider) you plug into.",
        "Used strictly for orchestration and the Gemini integration (ChatGoogleGenerativeAI, "
        "GoogleGenerativeAIEmbeddings). The loop itself is written out by hand, about 25 lines you can read.",
        "agent.py",
        "What is the difference between bind_tools() and with_structured_output()?")

    pdf.concept(
        "2.6  Structured output and Pydantic",
        "Pydantic describes data as Python classes with types and rules (title must be non-empty, type must be "
        "movie|podcast|article, reasoning at least 20 characters). Asking the model for output in that shape means "
        "no fragile text parsing.",
        "a form with labelled boxes instead of a blank page. You can check a form; you can only guess at an essay.",
        "Recommendation and RecommendationList define the contract. Layer 1 re-validates every candidate, so even "
        "a malformed answer is caught, not crashed on.",
        "backend/app/schemas.py",
        "Why validate again in the guardrail if the model was already asked for the schema?")

    pdf.concept(
        "2.7  MCP - Model Context Protocol",
        "An open standard for how AI applications request context and tools: JSON-RPC messages like initialize, "
        "resources/list, resources/read, tools/call. A server declares what it exposes; a client asks.",
        "a librarian's desk with a strict request slip. You may ask for exactly three named boxes; the librarian "
        "never lets you into the stacks.",
        "The MCP server exposes three read-only resources: local_bookmarks_db (opened with SQLite mode=ro), "
        "audio_notes_directory and reading_list.json. Paths are resolved and rejected if they escape the folder; files "
        "are size-capped. It runs in-process to save memory but speaks real MCP message shapes.",
        "backend/app/mcp_context.py - LocalContextServer, MCPLocalContextClient",
        "Name two separate mechanisms that make the MCP access read-only and scoped.")

    pdf.concept(
        "2.8  Hallucination and guardrails",
        "A hallucination is confident, fluent output that isn't true - an invented title, a wrong director, a dead "
        "link. A guardrail is a check outside the model that decides what may pass.",
        "a newspaper's fact-checking desk. Reporters (the model) write; nothing prints until facts are checked.",
        "Three layers produce one score: L1 schema/duplicate/constraints (30%), L2 live existence (50%), L3 grounded "
        "reasoning (20%). Deliver only at >= 0.85. The weights are arranged so any single hard failure lands below "
        "the line (fake title <= 0.50, duplicate <= 0.70, ungrounded = 0.80).",
        "backend/app/eval_harness.py, backend/app/verifiers.py",
        "A real film with a generic reason ('it is popular') - what score, and does it pass?")

    pdf.concept(
        "2.9  Fuzzy matching (rapidfuzz)",
        "Comparing strings by similarity rather than exact equality, scored 0-100. Different scorers forgive "
        "different things: word order (token_sort), extra words (token_set), substrings (partial).",
        "recognising a friend's handwriting even when a letter is smudged.",
        "Used for duplicates ('Arrival' vs your library), for matching claimed titles to search results, and for "
        "finding cited titles inside the reasoning. Title matching is deliberately asymmetric (see Part 4).",
        "eval_harness.layer1(), verifiers.title_similarity(), eval_harness.layer3()",
        "Why is token_set_ratio dangerous for checking a title the model claims exists?")

    pdf.concept(
        "2.10  Evals: offline suite and red-team probes",
        "An eval is a repeatable measurement of AI behaviour. Unit tests check code; evals check outcomes across many "
        "realistic inputs and report rates, not just pass/fail.",
        "a driving test route with known hazards, driven the same way every time so you can compare drivers.",
        "run_eval_suite.py sends 25 prompts through the exact production path and feeds 9 known-bad candidates "
        "straight into the gate. It reports pass rate, hallucination catch rate, average score and latency overhead "
        "to eval_report.json and exits non-zero below threshold, so it can block a CI build.",
        "backend/scripts/run_eval_suite.py, backend/tests/test_guardrail.py",
        "Why test the gate with known fakes rather than waiting for the model to hallucinate?")

    pdf.concept(
        "2.11  WebSockets and streaming",
        "A WebSocket is a connection that stays open so the server can push messages whenever it likes. Normal HTTP "
        "is one request, one response.",
        "a phone call instead of exchanging letters.",
        "The server pushes typed JSON events: status, eval_alert, recommendation, done (and error). Cards appear as "
        "soon as each passes. The browser reconnects with exponential backoff if the line drops.",
        "main.py ws_recommend(); frontend/src/hooks/useRecommendSocket.ts",
        "What would the user experience be if SHELF waited for all three cards before responding?")

    pdf.concept(
        "2.12  Async Python and FastAPI",
        "async/await lets one process juggle many waiting tasks (network calls) without threads. FastAPI is a web "
        "framework built on it, with automatic validation from Pydantic models.",
        "a waiter who takes table 2's order while table 1's food cooks, instead of standing at the kitchen door.",
        "The three verifications for a batch run at the same time with asyncio.gather, so checking three titles "
        "costs about as long as checking one. Slow CPU work (embedding) is pushed to a thread.",
        "eval_harness.evaluate_many(), main.py",
        "Why does parallel verification matter more than parallel embedding here?")

    pdf.concept(
        "2.13  SQLite as a vector store",
        "SQLite is a full SQL database in a single file, no server. SHELF stores each item's embedding as raw bytes "
        "(float32 BLOB) next to the row.",
        "keeping each book's index card inside the book instead of in a separate building.",
        "One file holds the library, the vectors and the eval log. Rows embedded by a different model are "
        "re-embedded automatically, so switching models can't mix incompatible vectors.",
        "backend/app/db.py, rag.ensure_embeddings()",
        "At what library size would you stop using this approach, and what would you move to?")

    pdf.concept(
        "2.14  A single-page app served by the backend",
        "React builds the UI; Vite compiles it to static files; Tailwind supplies the styling. FastAPI serves those "
        "files and falls back to index.html for any non-API path.",
        "a shop and its stockroom under one roof: one address, one key, no couriers between buildings.",
        "build.sh compiles the frontend and copies it to backend/static, so the whole app is one Render service with "
        "no CORS setup and one URL. The design system (Sanzo Wada #218 Plum & Celadon) lives in tailwind.config.js.",
        "build.sh, main.py spa(), frontend/",
        "What problem disappears when the frontend and API share one origin?")

    pdf.concept(
        "2.15  Ephemeral filesystems, cold starts and local-first",
        "On Render's free tier, files written while the app runs vanish on every restart, redeploy or sleep "
        "(after ~15 idle minutes). A cold start is the first boot after that. Local-first means the user's own device "
        "keeps a copy of their data.",
        "a hotel room cleaned every morning. Keep your valuables in your own bag.",
        "On boot SHELF re-seeds the 80 items and the MCP bookmarks file if missing. Items you log are also saved in "
        "your browser (localStorage) and re-sent after a restart; the log endpoint ignores duplicates, so re-sending "
        "is safe.",
        "main.py lifespan(); frontend/src/localLog.ts; db.find_item()",
        "Why must the log endpoint be idempotent for the re-sync to be safe?")


# --------------------------------------------------------------- part 3
def part3(pdf: Guide):
    pdf.part("3", "Decisions and trade-offs", "Every choice gave something up.\nKnowing what is the difference between using a tool and engineering with it.")
    pdf.add_page()
    pdf.h1("Decisions")
    D = pdf.decision

    D("3.1  Model: Gemini 3.5 Flash-Lite through LangChain",
      "gemini-3.5-flash-lite via langchain-google-genai, set by the GEMINI_MODEL env var.",
      "Larger Gemini models; Claude or OpenAI models; the raw google-genai SDK.",
      "The brief required Gemini and LangChain. Flash-Lite is fast and cheap, and the hard part (truth) is handled "
      "by the guardrail, not by model size. Google retired gemini-2.5-flash for new users, and its error named this model.",
      "A smaller model makes more mistakes, so more candidates get intercepted and retried (extra latency).",
      "Intercept rate climbs in the eval suite, or reasoning quality becomes the complaint rather than accuracy.")

    D("3.2  Hand-written tool loop instead of a prebuilt agent",
      "bind_tools() + an explicit loop of up to 4 rounds + with_structured_output().",
      "LangChain's prebuilt agent constructors (create_agent / AgentExecutor), LangGraph.",
      "LangChain's agent APIs have changed a lot between versions; a ~25-line loop is stable, readable in an interview "
      "and lets SHELF force both tools and record exactly what was retrieved for Layer 3.",
      "No built-in tracing, memory or graph features; you maintain the loop.",
      "You need branching multi-step plans, human-in-the-loop pauses or persistent agent state (then LangGraph).")

    D("3.3  Vector store: SQLite + NumPy",
      "Float32 BLOBs in SQLite; one cached normalised matrix; brute-force cosine.",
      "Chroma, FAISS, Pinecone, pgvector, sqlite-vec.",
      "Render free = 512 MB RAM. 80 x 3072 floats is about 1 MB; brute force is microseconds. Zero extra services, "
      "zero cost, nothing to explain away.",
      "Brute force scales linearly; no approximate-nearest-neighbour index, no metadata filtering in the database.",
      "Tens of thousands of items, or multiple users (then pgvector or sqlite-vec).")

    D("3.4  Embeddings from the Gemini API, not a local model",
      "models/gemini-embedding-001 via LangChain; a hashing embedder only when no key is set.",
      "sentence-transformers / PyTorch locally.",
      "PyTorch alone can exceed the 512 MB limit. An API call keeps the server tiny.",
      "A network dependency and per-call cost; vectors from different models can't be mixed (handled by re-embedding).",
      "You need offline operation or very high embedding volume.")

    D("3.5  MCP in-process rather than as a separate server",
      "Real MCP JSON-RPC message shapes over an in-process transport.",
      "The official MCP SDK with a stdio subprocess or an HTTP server.",
      "A second process costs memory on the free tier. In-process keeps the contract (scope, read-only, typed "
      "messages) while staying light.",
      "Not interoperable with external MCP clients as-is; the 'transport' is a function call.",
      "Other tools (an IDE, Claude Desktop) should reuse the same local-context server: swap in the SDK transport.")

    D("3.6  WebSocket for streaming",
      "One WebSocket per page with typed JSON events and reconnect.",
      "Server-Sent Events (SSE), long polling, a single slow HTTP response.",
      "The UI shows progress, intercepts and cards as they happen; the brief asked for WebSockets. Two-way also allows "
      "cancel or follow-up messages later.",
      "More moving parts than SSE (reconnect logic, proxies that dislike long connections).",
      "If the stream is only ever one-way, SSE is simpler and plays nicer with some proxies.")

    D("3.7  Weights 0.30 / 0.50 / 0.20 and a 0.85 gate",
      "L1 all-or-nothing; L2 graded by match confidence; L3 graded by citation strength.",
      "Equal weights; a learned scorer; an LLM-as-judge.",
      "Existence is the core promise so it carries half. The numbers were chosen so any one hard failure falls "
      "under 0.85, while small fuzziness (a title variant) can still pass. Deterministic checks are cheap, "
      "explainable and testable.",
      "Hand-set weights; no judgement of reasoning quality beyond 'cites something real'.",
      "Users complain about relevance rather than truth: add an LLM-judge layer for reasoning quality.")

    D("3.8  Fail closed",
      "If a source can't be reached, the candidate is not delivered.",
      "Fail open (deliver unverified items with a warning).",
      "The product promise is 'nothing fake reaches you'. Two verified picks beat three where one might be invented.",
      "Outages or rate limits reduce results; on this cloud sandbox movies and articles couldn't be verified at all.",
      "Never for this product's promise - but you might show a clearly labelled 'unverified' section in a different product.")

    D("3.9  Verification sources",
      "Podcasts: Apple Podcasts Search API. Movies: TMDB if keyed, else Wikipedia. Articles: HTTP HEAD 200 + page-title match.",
      "OMDb, Spotify, Listen Notes, a search engine API.",
      "All free and public. Apple's search stopped returning movies, so the no-key movie path moved to Wikipedia, "
      "which also provides posters. The article title match stops a real-but-wrong URL from passing as strongly.",
      "Some publishers block bots (403), so good articles from them fail closed; Wikipedia rate-limits bursts.",
      "You add TMDB_API_KEY (richer movie data and director checks), or a paid source for articles.")

    D("3.10  Asymmetric title matching",
      "Lenient only when the claimed title fits inside the real one.",
      "Symmetric token_set_ratio (the first version).",
      "Invented subtitles are a classic hallucination shape: 'Signal & Noise: The Cartographers' Hour' matched a real "
      "'Signal & Noise' at 0.97 before the fix.",
      "A real show listed under a longer official title could need the model to use the exact name.",
      "Never loosen it without adding a red-team probe for the case you're unlocking.")

    D("3.11  Creator checks weighted by media type",
      "Wrong director halves L2 (fails). Podcast creator mismatch multiplies by 0.8 (flagged, can pass).",
      "One rule for all types.",
      "Directors are unambiguous; Apple often lists a network (Gimlet, NPR) where a model writes the host's name.",
      "A podcast with an invented host but a real title can still pass with a flag.",
      "You find a source that reliably lists podcast hosts.")

    D("3.12  Auto-retry, max 2, with exact reasons",
      "Failed candidates go back to the agent as 'REJECTED X - reason' with exclusions; passed ones are kept.",
      "No retry; unlimited retry; regenerate everything.",
      "Precise feedback lets the model fix the actual problem (pick another title, honour the time limit). Two retries "
      "bound latency and cost.",
      "Each retry is another model call plus verification (seconds).",
      "Logs show retries rarely succeed on the second attempt: then cut to 1.")

    D("3.13  Offline demo mode with labelled decoys",
      "Without a key, a deterministic planner uses the same tools and gate over a 48-title catalog of real items; "
      "'stress test' prompts add one clearly labelled fake from demo_decoys.json.",
      "Mock everything; require a key to run at all.",
      "The app, tests and demo work anywhere, and the interception can be shown honestly - the fake is declared in "
      "code and docs, never presented as model output. Gemini mode never injects decoys.",
      "Offline picks are limited to the catalog (why 'Bollywood' failed until 10 Hindi comedies were added).",
      "Always prefer Gemini mode for real use; the offline mode is a safety net and a demo tool.")

    D("3.14  One Render service",
      "FastAPI serves API, WebSocket and the built SPA.",
      "Static site on a CDN + separate API service.",
      "One URL, no CORS, one free service, one deploy.",
      "The free service sleeps; the first visit after idle waits for a cold start; static files aren't on a CDN.",
      "Traffic grows or you need the UI to load instantly while the API wakes.")

    D("3.15  Persistence on a free tier: browser re-sync",
      "Logged items saved in localStorage and re-sent after a restart; idempotent POST.",
      "Render persistent disk (paid), a hosted database (e.g. Postgres), keeping it as-is.",
      "Free, fits 'local-first', and fixed the real bug (items vanished on every deploy) in an afternoon.",
      "Only that browser remembers; clearing site data or a new device loses the copy.",
      "You need the library on several devices, or other people use it: move to a hosted database.")

    D("3.16  Graceful degradation when Gemini fails",
      "On a Gemini error the run continues with the offline planner and says so; library search falls back to "
      "keyword matching if embeddings fail.",
      "Show an error and stop.",
      "A retired model returned zero results in a live demo. Degrading keeps the product useful and honest "
      "(the status line names the fallback).",
      "Fallback results are less personal than Gemini's.",
      "Never remove it; do add alerting so you notice fallbacks are happening.")


# --------------------------------------------------------------- part 4
def part4(pdf: Guide):
    pdf.part("4", "What went wrong, and what it taught", "Eleven real problems from building and deploying SHELF.\nThese make the best interview stories.")
    pdf.add_page()
    pdf.h1("Bug stories")
    S = pdf.story

    S("4.1  The fake that matched a real show",
      "The red-team probe 'Signal & Noise: The Cartographers' Hour' passed the gate.",
      "token_set_ratio ignores extra words, so the invented title scored 97 against a real show called 'Signal & Noise'.",
      "Asymmetric matching: lenient only when the claimed words are a subset of the real title. Locked in by a test.",
      "Guardrails need adversarial tests. A matcher that is generous in the convenient direction is generous to fakes.")

    S("4.2  The wrong director still passed",
      "A real film with an invented director scored above 0.85.",
      "A creator mismatch only shaved a little off L2, so the total stayed high.",
      "Creator mismatch now multiplies L2: 0.5 for films (fails), 0.8 for podcasts (flagged).",
      "Check that each failure mode crosses the threshold - do the arithmetic for every case, then test it.")

    S("4.3  Logging media crashed the server",
      "POST /api/library/log without a date returned 500.",
      "Pydantic doesn't run a validator on a field's default value unless you ask; consumed_at stayed None and "
      "SQLite's NOT NULL rejected it.",
      "Field(default=None, validate_default=True) so the validator fills in today's date.",
      "Exercise the real endpoint with minimal input, not just the happy path with every field filled.")

    S("4.4  Apple stopped answering movie searches",
      "iTunes Search returned 0 results for any film.",
      "Apple no longer returns movies from that API, so the planned no-key movie verifier had nothing to query.",
      "Switched the fallback movie verifier to Wikipedia's public API.",
      "Probe your dependencies before designing around them; public APIs change silently.")

    S("4.5  Wikipedia rejected every movie on Render",
      "Movie lookups failed with an HTTP error from the deployed server too.",
      "Wikimedia's policy rejects clients whose User-Agent has no contact URL.",
      "The User-Agent now includes the app's own public URL (Render provides RENDER_EXTERNAL_URL). Errors now log the "
      "status code, which confirmed the fix on the next build.",
      "Read the provider's rules, and make error messages carry the status code - 'HTTPStatusError' alone hid the cause.")

    S("4.6  Verified movies, but no posters",
      "Wikipedia verified all 30 films yet returned no images.",
      "The page-images API omits non-free images (film posters) unless pilicense=any is passed.",
      "Added pilicense=any; 30 of 30 posters resolved and library art went from 35 to 65 of 80.",
      "'It works' and 'it returns everything you need' are different checks.")

    S("4.7  'Under two hours' let a 167-minute film through",
      "The demo prompt delivered Solaris (167 min).",
      "The constraint parser only read digits; 'two' wasn't a number to it, so there was no constraint to enforce.",
      "Normalise number words ('two', 'an hour', 'half an hour') before parsing; tests added.",
      "Test with the exact phrasings your demo uses. A guardrail can only enforce constraints it can read.")

    S("4.8  'Something like Arrival' returned podcasts",
      "The offline planner answered a film request with podcasts.",
      "The prompt never says 'film'; the hashing embedder can't infer medium from a title.",
      "Prefer the media type of any library title named in the prompt (Gemini infers this on its own).",
      "Fallback components need the same product sense as the main path, because demos hit them.")

    S("4.9  Logged items vanished on refresh",
      "Media you logged disappeared.",
      "Render's free tier keeps no files between restarts; each of eight deploys in one session rebuilt the database "
      "from the seed data.",
      "Browser-side copy in localStorage, re-sent after restarts; the log endpoint became idempotent. Verified by "
      "logging, wiping the database, restarting and reloading.",
      "Know your platform's storage model before promising persistence. Reproduce the bug before trusting the fix.")

    S("4.10  The model disappeared",
      "In Gemini mode the first live run returned 0 of 3.",
      "Google retired gemini-2.5-flash for new users (404 NOT_FOUND); every agent call failed.",
      "Switched to gemini-3.5-flash-lite (named in the error) via the env var - no redeploy needed for the key - and "
      "added a fallback so a failed Gemini call degrades instead of returning nothing.",
      "Make the model a config value, read error bodies fully, and design for the provider being unavailable.")

    S("4.11  Rate limits looked like hallucinations",
      "Real Bollywood films (Fukrey, Chupke Chupke) were intercepted in testing.",
      "Wikipedia answered HTTP 429 (too many requests) to a burst of parallel lookups from a shared IP; fail-closed "
      "correctly refused to deliver them.",
      "Retry 429 responses with backoff (honouring Retry-After).",
      "Separate 'proved fake' from 'couldn't check'. Both block delivery, but only one is a model problem - your "
      "metrics should tell them apart.")


# --------------------------------------------------------------- part 5
def part5(pdf: Guide):
    pdf.part("5", "Limits, and what's next", "Say these before someone else does.")
    pdf.add_page()
    pdf.h1("Honest limitations")
    pdf.bullets([
        "Single user, no login. Anyone with the URL sees and can add to the same library.",
        "Server-side data is temporary on the free tier; only the logging browser keeps its additions.",
        "Truth is checked, taste is not: Layer 3 proves the reasoning cites a real retrieved item, not that the "
        "reasoning is good.",
        "Fail-closed means publisher bot-blocking (Medium, The Atlantic) removes some genuinely good articles.",
        "'Couldn't verify' (timeouts, 429s) and 'proved fake' both count as intercepts in the current metrics.",
        "The eval suite has not yet been run against real Gemini output; its numbers so far come from offline mode "
        "and from a sandbox that couldn't reach most sources.",
        "Cover art for 15 articles is a typeset placeholder because those sites expose no preview image.",
        "The free service sleeps; the first visit after ~15 idle minutes waits for a cold start.",
    ])
    pdf.h1("What to build next, and why")
    pdf.table([
        ("Next step", "Why it matters"),
        ("Run the eval suite in Gemini mode; commit eval_report.json results to the README", "Real numbers for the claims you make in interviews."),
        ("Split 'unverifiable' from 'fabricated' in the eval log", "Distinguishes infrastructure problems from model problems."),
        ("Cache verifier results by (type, title) in SQLite", "Fewer outbound calls, fewer 429s, faster repeat demos."),
        ("Hosted database (e.g. Postgres) + simple auth", "Real persistence across devices; enables multiple users."),
        ("LLM-as-judge Layer 4 for reasoning quality", "Catches 'true but unhelpful' recommendations."),
        ("Add TMDB_API_KEY", "Director-level checks for every film plus richer metadata."),
        ("Tracing (LangSmith or OpenTelemetry)", "See every tool call and prompt when a run goes wrong."),
        ("Swap the in-process MCP transport for the MCP SDK", "Lets other MCP clients reuse the same scoped local context."),
    ], [80, 90])


# --------------------------------------------------------------- part 6
def part6(pdf: Guide):
    pdf.part("6", "Practice", "Quiz, glossary, the 2-minute walkthrough, and a map of the code.")
    pdf.add_page()
    pdf.h1("Self-check quiz")
    qa = [
        ("What score does an invented podcast get, at best, and why?",
         "0.50. L2 (worth 0.50) is 0 because Apple has no such show; even perfect L1 (0.30) and L3 (0.20) only reach 0.50."),
        ("A real film that is already in your library?",
         "At most 0.70: L1 is all-or-nothing, and a duplicate zeroes it."),
        ("Real podcast, perfect constraints, reasoning 'everyone loves this show'?",
         "0.80: L3 is 0 because no retrieved item is cited. Blocked."),
        ("Why is the vector store fast enough without an index?",
         "About 80 vectors; one matrix-vector product over a pre-normalised, cached matrix takes microseconds."),
        ("What makes MCP access read-only?",
         "SQLite opened with mode=ro; files opened for reading only; no write methods exist on the server; paths "
         "outside the root are rejected; reads are size-capped."),
        ("Why is the log endpoint idempotent?",
         "The browser re-sends its saved items after every restart; idempotency on (title, type) makes repeats harmless."),
        ("What happens if Gemini is down?",
         "The run switches to the offline planner and says so; library search falls back to keyword matching. The "
         "guardrail still checks everything."),
        ("Why fail closed?",
         "The promise is 'nothing fake reaches you'. Unverifiable is treated like unproven, not like true."),
        ("Why asymmetric title matching?",
         "A claimed title that adds words a real title lacks is a common hallucination; leniency is allowed only for "
         "shorter claimed titles contained in the real one."),
        ("Where would you look first if movies stop verifying?",
         "The eval log reasons (which carry the HTTP status), then Render logs, then verifiers.verify_movie_*."),
    ]
    for i, (q, a) in enumerate(qa, 1):
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*PLUM)
        pdf.multi_cell(0, 5.4, clean(f"{i}. {q}"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*FOREST)
        pdf.multi_cell(0, 5.4, clean("   " + a), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    pdf.add_page()
    pdf.h1("Glossary")
    terms = [
        ("Agent", "A model that can choose to call tools and continue with their results."),
        ("Cold start", "The first boot after a server was stopped; on free tiers it comes with an empty disk."),
        ("Cosine similarity", "Similarity of two vectors by angle; 1 = same direction."),
        ("Embedding", "A list of numbers representing meaning, so similar texts are near each other."),
        ("Eval", "A repeatable measurement of AI behaviour across many inputs, reported as rates."),
        ("Fail closed", "When unsure, block. The opposite (fail open) lets things through."),
        ("Guardrail", "A check outside the model that decides what output may pass."),
        ("Hallucination", "Fluent, confident model output that isn't true."),
        ("Idempotent", "Doing it twice has the same effect as doing it once."),
        ("JSON-RPC", "A simple message format for calling methods remotely; MCP uses it."),
        ("LangChain", "A library offering a common interface to models, tools and structured output."),
        ("Local-first", "The user's device holds their data; the server is a helper, not the only copy."),
        ("MCP", "Model Context Protocol: a standard for how AI apps request context and tools with explicit scope."),
        ("Pydantic", "Python library for typed data models with validation."),
        ("RAG", "Retrieval-augmented generation: fetch relevant private data, then let the model generate with it."),
        ("Rate limit (429)", "A server telling you to slow down; retry later with backoff."),
        ("Red-team probe", "A deliberately bad input used to prove a safety check works."),
        ("Structured output", "Asking the model for data in a fixed schema instead of free text."),
        ("User-Agent", "The name a client sends with each HTTP request; some APIs require contact details in it."),
        ("WebSocket", "A long-lived two-way connection; lets the server push events."),
    ]
    pdf.table([("Term", "Meaning")] + terms, [40, 130])

    pdf.add_page()
    pdf.h1("The 2-minute walkthrough (updated)")
    script = [
        ("0:00  Problem", "\"Ask an AI for something niche and it will often invent a perfect-sounding title. I built SHELF, "
                          "a personal recommender where nothing reaches you without being verified against the real world.\""),
        ("0:15  The app", "Point at the library. \"These are my logged films, podcasts and essays. The agent reads them "
                          "through RAG, and my bookmarks and voice notes through a scoped, read-only MCP server.\""),
        ("0:35  A real request", "Type 'a silly Bollywood movie for easy viewing'. \"Gemini, via LangChain, calls two tools, "
                                 "returns structured recommendations, and each card is verified - here on Wikipedia - "
                                 "before it streams in over a WebSocket.\""),
        ("0:55  Stress test", "\"If the model invents a title, Layer 2 can't find it, the score drops to 0.30 or so, and it's "
                              "intercepted, logged and sent back with the reason. You see the strike-through and the replacement.\""),
        ("1:20  The scorecard", "Open Eval Log. \"30% rules and duplicates, 50% live existence, 20% grounded reasoning; "
                                "threshold 0.85, arranged so any single hard failure lands below it. An offline suite of 25 "
                                "prompts and 9 red-team probes reports catch rate and latency, and fails CI below threshold.\""),
        ("1:45  Engineering", "\"It runs on Render's free tier in 512 MB: SQLite plus NumPy vectors, no PyTorch, one service. "
                              "Deploying taught me real lessons - Wikipedia's bot policy, a retired model, an ephemeral disk - "
                              "so it now degrades gracefully instead of failing.\""),
    ]
    for head, body in script:
        pdf.h2(head)
        pdf.p(body)

    pdf.add_page()
    pdf.h1("Map of the code")
    pdf.table([
        ("File", "Responsibility"),
        ("backend/app/config.py", "All settings from env vars: model names, threshold 0.85, retries, User-Agent."),
        ("backend/app/db.py", "SQLite schema; library CRUD; eval_runs and eval_log; scorecard aggregation."),
        ("backend/app/rag.py", "Embedders, cached matrix, search_history() with keyword fallback."),
        ("backend/app/mcp_context.py", "Scoped read-only MCP server and the client the agent uses."),
        ("backend/app/agent.py", "LangChain tools, Gemini tool loop, structured output, offline planner, fallback."),
        ("backend/app/schemas.py", "Pydantic models; constraint parsing (incl. number words); duration parsing."),
        ("backend/app/verifiers.py", "Apple, TMDB, Wikipedia (+429 backoff), HTTP HEAD; title/creator similarity."),
        ("backend/app/eval_harness.py", "The three layers, the weighted score, failure feedback text."),
        ("backend/app/pipeline.py", "One run: agent -> gate -> stream -> retry -> summary."),
        ("backend/app/main.py", "FastAPI app, cold-start seeding, REST, WebSocket, SPA serving."),
        ("backend/scripts/seed_data.py", "80-item library, cover-art resolution, MCP bookmarks DB."),
        ("backend/scripts/run_eval_suite.py", "25 prompts + 9 probes -> eval_report.json; CI exit code."),
        ("backend/tests/test_guardrail.py", "Mocked-HTTP tests for every layer, verifier and the MCP scope."),
        ("frontend/src/App.tsx", "State, socket events, local-first re-sync on load."),
        ("frontend/src/localLog.ts", "localStorage copy of logged items."),
        ("frontend/src/components/*", "TopBar, LibraryPanel, RecommendPanel, RecCard, EvalLogDrawer, LogMediaModal, CoverArt."),
        ("build.sh, render.yaml", "Build the SPA into backend/static, seed, start Uvicorn on $PORT."),
    ], [62, 108])


def build() -> Path:
    pdf = Guide(format="A4")
    pdf.set_margins(20, 20, 20)
    pdf.set_auto_page_break(True, 20)
    cover(pdf)
    how_to_read(pdf)
    part1(pdf)
    part2(pdf)
    part3(pdf)
    part4(pdf)
    part5(pdf)
    part6(pdf)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUT))
    return OUT


if __name__ == "__main__":
    print(f"Wrote {build()}")
