"""LangChain agent orchestration for SHELF.

Two tools are exposed to Gemini through LangChain:
  * rag_history_search  - semantic search over the user's logged library (rag.py)
  * mcp_local_context   - scoped, read-only MCP client over local context (mcp_context.py)

The orchestration is an explicit LangChain tool-calling loop
(`ChatGoogleGenerativeAI.bind_tools` -> ToolMessage round-trips) followed by
`with_structured_output(RecommendationList)` for the Pydantic result. Everything
the tools return is recorded so the guardrail's groundedness layer can check
that the reasoning cites something that was actually retrieved.

Without GEMINI_API_KEY, `OfflineCatalogPlanner` stands in for Gemini so the UI,
tests and eval suite still run. It uses the same LangChain tools and the same
guardrail path; see its docstring for the clearly-labelled demo decoys.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, tool

from . import config, rag
from .mcp_context import MCPLocalContextClient
from .schemas import RecommendationList, UserConstraints

log = logging.getLogger("shelf.agent")
MAX_TOOL_ROUNDS = 4

SYSTEM_PROMPT = """You are SHELF, a careful personal media curator for ONE user.
You recommend movies, podcasts (whole shows) and articles.

Process:
1. ALWAYS call `rag_history_search` first to see what the user has logged and loved.
2. ALWAYS call `mcp_local_context` to check their bookmarks, voice-memo notes and reading list.
3. Then recommend items the user has NOT already logged.

Hard rules (an automated guardrail rejects violations and will send them back to you):
- Only recommend items that verifiably exist. Use exact official titles and the real creator
  (director for movies, host or network for podcasts, author for articles). Never invent.
- Podcasts are recommended as SHOWS, titled exactly as on Apple Podcasts.
- Articles MUST include the exact, real, canonical `url` of the article. Prefer stable, well-known
  URLs (author sites, major publications) that return HTTP 200.
- `duration`: runtime for movies ('112 min'), typical episode length for podcasts ('40 min'),
  reading time for articles ('15 min read'). Respect any time limit strictly.
- `reasoning` (2 sentences, second person) MUST mention by exact title at least one item returned
  by your tools, e.g. "Because you rated Arrival 5/5...".
- Leave `cover_url` empty; SHELF fills artwork from the verifying source.
- If you are unsure a niche item exists, choose a better-known one instead.
"""


@dataclass
class AgentRun:
    candidates: list[dict[str, Any]]
    context_items: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[str] = field(default_factory=list)


def build_tools(collector: list[dict[str, Any]], calls: list[str], mcp: MCPLocalContextClient) -> list[BaseTool]:
    """Fresh tool instances per run so retrieved context is captured per request."""

    @tool
    def rag_history_search(query: str, limit: int = 6) -> str:
        """Semantic search over the user's logged library (movies, podcasts, articles they've
        consumed), returning title, creator, type, rating (1-5) and their notes."""
        calls.append("rag_history_search")
        hits = rag.search_history(query, limit=max(1, min(int(limit), 10)))
        for h in hits:
            collector.append({"title": h["title"], "creator": h["creator"], "type": h["type"], "origin": "rag"})
        return json.dumps([
            {k: h[k] for k in ("title", "creator", "type", "rating", "notes", "similarity")} for h in hits
        ])

    @tool
    def mcp_local_context(query: str, limit: int = 5) -> str:
        """Read-only MCP access to the user's local context: local_bookmarks_db (saved-for-later
        items), audio_notes_directory (voice-memo transcripts about taste and mood) and
        reading_list.json. Use to personalise and to avoid what they already queued."""
        calls.append("mcp_local_context")
        hits = mcp.search(query, limit=max(1, min(int(limit), 10)))
        for h in hits:
            title = h.get("title") or h.get("file")
            if title:
                collector.append({"title": title, "creator": h.get("creator", ""), "origin": h["source"]})
        return json.dumps(hits)

    return [rag_history_search, mcp_local_context]


def _user_message(prompt: str, n: int, constraints: UserConstraints, feedback: list[str], exclude: list[str]) -> str:
    msg = [f"Request: {prompt}", f"Return exactly {n} recommendation(s).",
           f"Hard constraints parsed from the request: {constraints.describe()}."]
    if exclude:
        msg.append("Do NOT recommend any of these (already delivered or rejected): " + "; ".join(exclude))
    if feedback:
        msg.append("The guardrail REJECTED these previous candidates. Replace them and fix the cause:\n- "
                   + "\n- ".join(feedback))
    return "\n".join(msg)


class GeminiRecommendationAgent:
    mode = "gemini"

    def __init__(self) -> None:
        from langchain_google_genai import ChatGoogleGenerativeAI

        self.llm = ChatGoogleGenerativeAI(model=config.GEMINI_MODEL, google_api_key=config.GEMINI_API_KEY,
                                          temperature=0.4)
        self.mcp = MCPLocalContextClient()

    async def propose(self, prompt: str, n: int, constraints: UserConstraints,
                      feedback: list[str] | None = None, exclude: list[str] | None = None) -> AgentRun:
        collector: list[dict[str, Any]] = []
        calls: list[str] = []
        tools = build_tools(collector, calls, self.mcp)
        by_name = {t.name: t for t in tools}
        llm_tools = self.llm.bind_tools(tools)

        messages: list[BaseMessage] = [
            SystemMessage(SYSTEM_PROMPT),
            HumanMessage(_user_message(prompt, n, constraints, feedback or [], exclude or [])),
        ]
        for _ in range(MAX_TOOL_ROUNDS):
            ai: AIMessage = await llm_tools.ainvoke(messages)
            messages.append(ai)
            if not ai.tool_calls:
                break
            for tc in ai.tool_calls:
                t = by_name.get(tc["name"])
                out = await t.ainvoke(tc["args"]) if t else f"Unknown tool {tc['name']}"
                messages.append(ToolMessage(content=str(out), tool_call_id=tc["id"]))

        # Guarantee grounding context even if the model skipped a tool.
        for name in ("rag_history_search", "mcp_local_context"):
            if name not in calls:
                out = await by_name[name].ainvoke({"query": prompt})
                messages.append(HumanMessage(f"[{name} results for the request]\n{out}"))

        messages.append(HumanMessage(
            f"Now output the final {n} recommendation(s) as structured data, following every hard rule."))
        structured = self.llm.with_structured_output(RecommendationList)
        result = await structured.ainvoke(messages)
        cands = [r.model_dump() for r in (result.recommendations if result else [])][:n]
        return AgentRun(cands, collector, calls)


class OfflineCatalogPlanner:
    """Deterministic stand-in for Gemini when no API key is configured.

    It drives the same LangChain tools, ranks a curated catalog of real titles
    (data/candidate_catalog.json) against the request with the same embedder,
    and writes reasoning grounded in the retrieved items.

    DEMO DECOYS: for prompts that ask for a hallucination stress test or very
    obscure picks, the first attempt deliberately includes one fabricated
    title from data/demo_decoys.json. This exists only so the guardrail has a
    real hallucination to intercept in offline demos; Gemini mode never uses it.
    """

    mode = "offline-demo"

    def __init__(self) -> None:
        data = config.DATA_DIR
        self.catalog = json.loads(Path(data / "candidate_catalog.json").read_text())
        self.decoys = json.loads(Path(data / "demo_decoys.json").read_text())
        self.mcp = MCPLocalContextClient()
        import numpy as np

        self._np = np
        # Always local: the planner must work even when Gemini is unreachable.
        self._emb = rag.HashEmbedder()
        self._vecs = np.asarray(self._emb.embed_documents([self._text(c) for c in self.catalog]), dtype=np.float32)

    @staticmethod
    def _text(c: dict[str, Any]) -> str:
        return f"{c['type']}: {c['title']} by {c['creator']}. {c.get('tags', '')}"

    async def propose(self, prompt: str, n: int, constraints: UserConstraints,
                      feedback: list[str] | None = None, exclude: list[str] | None = None) -> AgentRun:
        from .schemas import duration_minutes

        collector: list[dict[str, Any]] = []
        calls: list[str] = []
        tools = {t.name: t for t in build_tools(collector, calls, self.mcp)}
        rag_hits = json.loads(await tools["rag_history_search"].ainvoke({"query": prompt, "limit": 6}))
        await tools["mcp_local_context"].ainvoke({"query": prompt, "limit": 4})

        excluded = {e.lower() for e in (exclude or [])}
        q = self._np.asarray(self._emb.embed_query(prompt), dtype=self._np.float32)
        sims = self._vecs @ q / ((self._np.linalg.norm(self._vecs, axis=1) * (self._np.linalg.norm(q) or 1)) + 1e-9)
        # "Something like Arrival" names no media type; prefer the type of any
        # library title mentioned (Gemini infers this on its own).
        preferred = set(constraints.types)
        if not preferred:
            from . import db

            low = prompt.lower()
            preferred = {typ for title, _, typ in db.library_titles()
                         if len(title) >= 4 and title.lower() in low}
        order = sorted(self._np.argsort(-sims).tolist(),
                       key=lambda i: 0 if not preferred or self.catalog[i]["type"] in preferred else 1)

        picks: list[dict[str, Any]] = []
        if not feedback and any(w in prompt.lower() for w in ("stress test", "hallucination", "obscure")):
            decoy = next((d for d in self.decoys
                          if not constraints.types or d["type"] in constraints.types), None)
            if decoy and decoy["title"].lower() not in excluded:
                picks.append(dict(decoy))
        for idx in order:
            c = self.catalog[int(idx)]
            if len(picks) >= n:
                break
            if c["title"].lower() in excluded:
                continue
            if constraints.types and c["type"] not in constraints.types:
                continue
            mins = duration_minutes(c["duration"])
            if constraints.max_minutes and (mins is None or mins >= constraints.max_minutes):
                continue
            picks.append(dict(c))

        anchors = [h for h in rag_hits if h["rating"] >= 4] or rag_hits
        out = []
        for i, c in enumerate(picks[:n]):
            if "reasoning" not in c:
                same = [h for h in anchors if h["type"] == c["type"]] or anchors
                a = same[i % len(same)] if same else None
                c["reasoning"] = (
                    f"Because you rated {a['title']} {a['rating']}/5, this shares its {c.get('hook', 'sensibility')}. "
                    f"{c.get('pitch', '')}".strip() if a else c.get("pitch", "A strong match for your request.")
                )
            c.pop("tags", None); c.pop("hook", None); c.pop("pitch", None)
            c.setdefault("cover_url", "")
            c.setdefault("url", "")
            out.append(c)
        return AgentRun(out, collector, calls)


_agent: GeminiRecommendationAgent | OfflineCatalogPlanner | None = None
_fallback: OfflineCatalogPlanner | None = None


def get_fallback_agent() -> OfflineCatalogPlanner:
    """Used for a run when the Gemini call itself fails (retired model, quota, outage)."""
    global _fallback
    if _fallback is None:
        _fallback = OfflineCatalogPlanner()
    return _fallback


def get_agent() -> GeminiRecommendationAgent | OfflineCatalogPlanner:
    global _agent
    if _agent is None:
        _agent = GeminiRecommendationAgent() if config.llm_enabled() else OfflineCatalogPlanner()
        log.info("SHELF agent mode: %s", _agent.mode)
    return _agent
