"""Generate private_docs/shelf_explainer.pdf: a plain-English guide to SHELF
plus a 2-minute interview walkthrough.

    pip install fpdf2
    python scripts/generate_explainer_pdf.py

private_docs/ is git-ignored: this PDF is for you, not for GitHub.
"""
from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "private_docs" / "shelf_explainer.pdf"

PLUM = (54, 29, 46)
RUST = (200, 85, 46)
FOREST = (61, 90, 66)
SAGE = (189, 200, 185)
CANVAS = (229, 234, 224)
LINEN = (250, 249, 245)


def clean(s: str) -> str:
    """Core PDF fonts are Latin-1 only."""
    return (s.replace("—", " - ").replace("–", "-").replace("→", "->")
             .replace("’", "'").replace("“", '"').replace("”", '"')
             .replace("·", "-").replace("≤", "<=").replace("≥", ">="))


class Doc(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Times", "I", 9)
        self.set_text_color(*PLUM)
        self.cell(0, 8, "SHELF - private explainer", align="L")
        self.set_draw_color(*SAGE)
        self.line(self.l_margin, 18, self.w - self.r_margin, 18)
        self.ln(12)

    def footer(self):
        self.set_y(-14)
        self.set_font("Courier", "", 8)
        self.set_text_color(130, 110, 120)
        self.cell(0, 8, f"{self.page_no()}", align="C")

    def h1(self, text: str):
        self.set_font("Times", "", 24)
        self.set_text_color(*PLUM)
        self.multi_cell(0, 11, clean(text))
        self.set_draw_color(*RUST)
        self.set_line_width(0.8)
        self.line(self.l_margin, self.get_y() + 1, self.l_margin + 25, self.get_y() + 1)
        self.set_line_width(0.2)
        self.ln(6)

    def h2(self, text: str):
        self.ln(2)
        self.set_font("Times", "B", 14)
        self.set_text_color(*PLUM)
        self.multi_cell(0, 7, clean(text))
        self.ln(1)

    def p(self, text: str):
        self.set_font("Helvetica", "", 10.5)
        self.set_text_color(40, 30, 38)
        self.multi_cell(0, 5.6, clean(text))
        self.ln(2.5)

    def bullets(self, items: list[str]):
        self.set_font("Helvetica", "", 10.5)
        for it in items:
            self.set_text_color(*RUST)
            self.cell(5, 5.6, "-")
            self.set_text_color(40, 30, 38)
            self.multi_cell(0, 5.6, clean(it))
            self.ln(0.8)
        self.ln(2)

    def callout(self, text: str, color=FOREST):
        self.set_fill_color(*CANVAS)
        self.set_draw_color(*color)
        y = self.get_y()
        self.set_font("Times", "I", 11.5)
        self.set_text_color(*PLUM)
        self.set_x(self.l_margin + 4)
        self.multi_cell(self.w - self.l_margin - self.r_margin - 4, 6, clean(text), fill=True)
        self.set_line_width(1.2)
        self.line(self.l_margin, y, self.l_margin, self.get_y())
        self.set_line_width(0.2)
        self.ln(4)

    def table(self, rows: list[tuple[str, ...]], widths: list[float]):
        self.set_draw_color(*SAGE)
        for i, row in enumerate(rows):
            self.set_font("Helvetica", "B" if i == 0 else "", 9.5)
            self.set_fill_color(*(CANVAS if i == 0 else LINEN))
            self.set_text_color(*PLUM)
            # height = tallest cell
            lines = max(len(self.multi_cell(w - 2, 5, clean(c), align="L", dry_run=True, output="LINES")) for c, w in zip(row, widths))
            h = 5 * lines + 2
            x, y = self.get_x(), self.get_y()
            if y + h > self.h - 20:
                self.add_page()
                x, y = self.get_x(), self.get_y()
            for c, w in zip(row, widths):
                self.rect(x, y, w, h, "DF")
                self.set_xy(x + 1, y + 1)
                self.multi_cell(w - 2, 5, clean(c), align="L")
                x += w
            self.set_xy(self.l_margin, y + h)
        self.ln(4)


def build() -> Path:
    pdf = Doc(format="A4")
    pdf.set_margins(20, 20, 20)
    pdf.set_auto_page_break(True, 20)

    # ---------------------------------------------------------------- cover
    pdf.add_page()
    pdf.set_fill_color(*CANVAS)
    pdf.rect(0, 0, pdf.w, pdf.h, "F")
    pdf.set_y(70)
    pdf.set_font("Times", "", 54)
    pdf.set_text_color(*PLUM)
    pdf.cell(0, 20, "S H E L F", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Times", "I", 15)
    pdf.cell(0, 10, "A plain-English explainer and a 2-minute interview walkthrough", align="C",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*RUST)
    pdf.set_line_width(1)
    pdf.line(pdf.w / 2 - 15, 112, pdf.w / 2 + 15, 112)
    pdf.set_y(125)
    pdf.set_font("Courier", "", 9.5)
    pdf.set_text_color(90, 70, 85)
    pdf.multi_cell(0, 5.5, "RAG  -  LangChain agent  -  client-side MCP  -  WebSocket streaming\n"
                           "3-layer guardrail with auto-retry  -  offline eval suite  -  Render free tier",
                   align="C")
    pdf.set_y(-40)
    pdf.set_font("Times", "I", 10)
    pdf.cell(0, 6, "Private - not committed to GitHub (private_docs/ is git-ignored)", align="C")

    # ------------------------------------------------------- what & why
    pdf.add_page()
    pdf.h1("What SHELF is, in one breath")
    pdf.p("SHELF is a personal media diary that recommends what to watch, listen to or read next. "
          "It knows what you have already logged and how you rated it, it can glance at your private "
          "notes and bookmarks, and it asks an AI model (Google Gemini) to suggest new things. "
          "The important part: before any suggestion reaches you, an automatic inspector checks that "
          "the thing actually exists, that you have not already seen it, that it fits what you asked for, "
          "and that the explanation is based on your real history.")
    pdf.callout("The one-line pitch: \"A recommender that is not allowed to make things up. Every "
                "suggestion is fact-checked against live sources before you see it, and if the AI "
                "invents something, the system catches it and makes the AI try again.\"")

    pdf.h2("Why that matters")
    pdf.p("Language models are confident even when they are wrong. Ask for an 'obscure podcast about "
          "1970s Baltic radio' and a model may invent a perfect-sounding title and host. In a "
          "recommender, that is a broken promise: you go looking and nothing is there. SHELF treats "
          "that as an engineering problem, with a measurable score, a gate, logs and a test suite, "
          "rather than hoping a better prompt will fix it.")

    pdf.h2("An everyday analogy")
    pdf.bullets([
        "Your library is your diary of everything you have watched, heard and read, with star ratings and notes.",
        "RAG is a librarian who, before suggesting anything, pulls the five diary pages most similar to your request.",
        "MCP is a permission slip that lets the assistant read three specific folders on your desk (bookmarks, voice memos, reading list) and nothing else, read-only.",
        "The LangChain agent is the assistant who reads those pages, thinks, and writes three suggestions in a strict form.",
        "The guardrail is the fact-checker at the door. Each suggestion gets a score out of 1.0, and anything below 0.85 is sent back with a note saying exactly what was wrong.",
        "WebSocket streaming is the assistant talking you through it live instead of making you wait in silence.",
    ])

    # ------------------------------------------------------- the pieces
    pdf.add_page()
    pdf.h1("The pieces, one by one")
    pdf.h2("1. The database (SQLite)")
    pdf.p("One file, shelf.db, holds about 80 seeded items (30 films, 25 podcasts, 25 articles): title, "
          "creator, type, rating, notes, date and cover art. Each item also stores its embedding, a list "
          "of numbers that captures its meaning. There is no separate vector database, because the "
          "numbers simply sit next to the row.")
    pdf.h2("2. RAG: retrieval-augmented generation")
    pdf.p("When you ask for something, your request is also turned into numbers with Gemini embeddings. "
          "SHELF compares it to every item using cosine similarity, which measures how closely two lists of numbers "
          "point in the same direction, and hands the closest matches to the AI. That is the 'retrieval' that grounds "
          "the 'generation'. It is done with NumPy, so it fits Render's free 512 MB server: no PyTorch, "
          "no heavy local model.")
    pdf.h2("3. MCP: Model Context Protocol")
    pdf.p("MCP is an open standard for how AI tools request context. SHELF includes a small MCP server "
          "that exposes exactly three resources (local_bookmarks_db, audio_notes_directory and "
          "reading_list.json) and a client the agent talks to using MCP's JSON-RPC messages. The server "
          "opens the bookmarks database in read-only mode, refuses any path outside its folder, and caps "
          "file sizes. That is what 'scoped, read-only' means.")
    pdf.h2("4. The LangChain agent")
    pdf.p("LangChain connects Gemini to two tools: rag_history_search and mcp_local_context. Gemini "
          "decides when to call them, reads the results, and then returns a structured answer that must "
          "match a Pydantic schema: title, creator, type, duration, reasoning, cover_url, plus a url for "
          "articles. Structured output means the rest of the system never has to parse free text.")
    pdf.h2("5. Streaming over WebSocket")
    pdf.p("The browser keeps one open connection. The server pushes small JSON events as they happen: "
          "'status' (what it is doing), 'eval_alert' (something was intercepted), 'recommendation' (a "
          "verified card) and 'done' (a summary). Cards appear one by one, which feels fast and shows the "
          "guardrail working.")
    pdf.h2("6. One deployable service")
    pdf.p("FastAPI serves the API, the WebSocket and the built React site from the same address, so the "
          "whole app is one free Render web service. build.sh builds the frontend, copies it into the "
          "backend and seeds the database.")

    # ------------------------------------------------------- guardrail
    pdf.add_page()
    pdf.h1("The guardrail, in detail")
    pdf.p("Every candidate gets a guardrail_score between 0 and 1:")
    pdf.callout("score = 0.30 x Layer 1  +  0.50 x Layer 2  +  0.20 x Layer 3      (must be >= 0.85)", RUST)
    pdf.table([
        ("Layer", "Question it answers", "How"),
        ("L1 - 30%\nSchema, duplicate, constraint", "Is it well-formed, new to me, and within my limits?",
         "Pydantic validation; rapidfuzz fuzzy-match against the library; parsed constraints such as 'under 45 minutes' or 'podcasts only'. All checks must pass."),
        ("L2 - 50%\nLive existence", "Does this thing really exist, by that creator?",
         "Podcasts: Apple Podcasts Search API. Movies: TMDB, or Wikipedia if there is no TMDB key. Articles: HTTP HEAD must return 200, plus a page-title match."),
        ("L3 - 20%\nGroundedness", "Is the explanation based on my real history?",
         "The reasoning must name, by title, something the RAG or MCP tools actually returned."),
    ], [38, 50, 82])
    pdf.h2("Why these weights work")
    pdf.bullets([
        "A made-up title scores 0 on Layer 2, so the best it can do is 0.50: always blocked.",
        "A duplicate or a too-long episode scores 0 on Layer 1, so at most 0.70: always blocked.",
        "A real item with generic, ungrounded reasoning scores 0.80: blocked. Real but lazy is not enough.",
        "A wrong director halves Layer 2: blocked. A podcast creator mismatch only costs 20%, because Apple often lists the network rather than the host.",
        "Only real, new, in-constraint and grounded items clear 0.85.",
    ])
    pdf.h2("Auto-retry")
    pdf.p("A blocked candidate is logged to the eval_log table and sent back to the agent with the exact "
          "reason, for example: \"REJECTED 'The Lantern Archive' - No podcast titled ... found on Apple "
          "Podcasts\". The agent gets at most 2 retries. Items that passed are kept, and only the gaps "
          "are refilled.")
    pdf.h2("A subtle bug the tests caught")
    pdf.p("Early on, an invented title, 'Signal & Noise: The Cartographers' Hour', passed because a real "
          "show called 'Signal & Noise' exists and the fuzzy matcher ignored the extra words. The fix: "
          "matching is now asymmetric. A short claimed title inside a longer real one is fine; a claimed "
          "title that adds words is not. That is a good interview story about testing guardrails "
          "adversarially.")

    # ------------------------------------------------------- evals
    pdf.add_page()
    pdf.h1("How it is measured")
    pdf.p("backend/scripts/run_eval_suite.py runs 25 prompts through the exact production path, including "
          "deliberately obscure ones, plus 9 red-team probes. The probes are known-bad candidates fed "
          "straight into the guardrail: invented podcast, invented film, invented article, dead URL by a "
          "real author, plausible-sounding fake, library duplicate, runtime breaker, ungrounded "
          "reasoning, broken schema. It writes eval_report.json with:")
    pdf.bullets([
        "Pass rate: delivered recommendations / requested.",
        "Hallucination catch rate: the share of known fabrications intercepted (target 100%).",
        "Average guardrail score of what was delivered.",
        "Latency overhead: how much of each run is spent verifying.",
        "It exits with an error if the pass rate falls below the threshold, so it can gate CI.",
    ])
    pdf.p("Unit tests (pytest) mock every HTTP source, so the logic is tested without network or API keys. "
          "Without a Gemini key the app runs in an offline demo mode: a deterministic planner uses the same "
          "tools and guardrail, and adds one clearly labelled fake title for 'stress test' prompts so the "
          "interception can be shown anywhere.")

    # ------------------------------------------------------- walkthrough
    pdf.add_page()
    pdf.h1("The 2-minute interview walkthrough")
    script = [
        ("0:00 - The problem (15s)",
         "\"LLM recommenders hallucinate: ask for something niche and they invent a convincing title. "
         "I built SHELF, a personal recommender where nothing reaches the user without being verified.\""),
        ("0:15 - Show the UI (20s)",
         "Point at the library on the left: real items, cover art, ratings, and the 'Local Context: "
         "Connected (MCP)' line. \"This is my diary. The agent can read it through RAG, and my local notes "
         "through a scoped, read-only MCP server.\""),
        ("0:35 - Normal request (20s)",
         "Click 'History podcasts under 45 minutes'. \"It's streaming over a WebSocket. The agent is calling "
         "its two LangChain tools, then each card arrives with 'Verified - Apple Podcasts' and a score.\""),
        ("0:55 - Hallucination Stress Test (30s)",
         "Click the stress test. \"Here it proposed a podcast that doesn't exist. Layer 2 searched Apple "
         "Podcasts, found nothing, and the score dropped to 0.30. It was intercepted, logged, and sent back "
         "to the agent with the reason, and the replacement passed. The user never saw the fake.\""),
        ("1:25 - Eval Log (20s)",
         "Open Eval Log. \"Every candidate has per-layer scores: 30% schema, duplicate and constraints; 50% "
         "live existence; 20% grounded reasoning; the threshold is 0.85. Offline, a 25-prompt suite plus "
         "red-team probes reports the catch rate and latency overhead and fails CI below threshold.\""),
        ("1:45 - Engineering choices (15s)",
         "\"It runs in 512 MB on Render's free tier: SQLite plus NumPy vectors with Gemini embeddings, no "
         "PyTorch, and FastAPI serves the React build, so it's one service.\""),
    ]
    for head, body in script:
        pdf.h2(head)
        pdf.p(body)

    pdf.add_page()
    pdf.h1("Likely follow-up questions")
    qa = [
        ("Why not just prompt the model to be accurate?",
         "Prompts reduce hallucinations; they do not eliminate them. A gate makes the guarantee "
         "independent of the model, and the eval suite measures it."),
        ("Why weights of 0.30 / 0.50 / 0.20?",
         "Existence is the core promise, so it carries half. The weights are chosen so any single hard "
         "failure (fake title, duplicate, constraint break, ungrounded reasoning) lands below 0.85."),
        ("What if a verification API is down?",
         "It fails closed: unverifiable means not delivered. It is better to show two verified picks than three where one might be fake."),
        ("Isn't fuzzy matching risky?",
         "Yes, which is why there are red-team probes. The 'Signal & Noise' case led to asymmetric title "
         "matching, and a test now locks that in."),
        ("Why MCP for local files?",
         "It is a standard contract with explicit scope. The agent cannot wander the filesystem; it can only "
         "ask the server for three named, read-only resources."),
        ("How would you scale it?",
         "Move vectors to pgvector or sqlite-vec, cache verifier results by title, run verification with "
         "per-host rate limits, and add an LLM-as-judge layer for reasoning quality."),
        ("Latency cost?",
         "Verification runs in parallel per candidate and is reported as guardrail overhead in the eval "
         "report. It is the price of the guarantee, and the stream hides most of it."),
    ]
    for q, a in qa:
        pdf.h2(q)
        pdf.p(a)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUT))
    return OUT


if __name__ == "__main__":
    print(f"Wrote {build()}")
