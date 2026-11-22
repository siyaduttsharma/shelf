"""Recommendation run: agent -> guardrail gate -> auto-retry, as a stream of events.

Shared by the WebSocket endpoint and the offline eval suite so both exercise
exactly the same path.
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any, AsyncIterator

import httpx

from . import config, db, eval_harness
from .agent import get_agent, get_fallback_agent
from .schemas import parse_constraints
from .verifiers import make_client

log = logging.getLogger("shelf.pipeline")


async def recommend_stream(prompt: str, n: int | None = None, *,
                           client: httpx.AsyncClient | None = None) -> AsyncIterator[dict[str, Any]]:
    n = n or config.DEFAULT_REC_COUNT
    agent = get_agent()
    run_id = uuid.uuid4().hex[:12]
    t_start = time.perf_counter()
    guard_ms = 0.0
    db.start_run(run_id, prompt, agent.mode)
    constraints = parse_constraints(prompt)

    own_client = client is None
    client = client or make_client()

    delivered: list[dict[str, Any]] = []
    scores: list[float] = []
    intercepted: list[dict[str, Any]] = []
    feedback: list[str] = []
    tried: list[str] = []
    attempt = 0
    try:
        yield {"type": "status", "content": "Searching library & scoped MCP context...", "run_id": run_id,
               "mode": agent.mode, "constraints": constraints.model_dump()}
        while attempt <= config.MAX_RETRIES and len(delivered) < n:
            need = n - len(delivered)
            if attempt:
                yield {"type": "status", "content": f"Retry {attempt}/{config.MAX_RETRIES}: agent is replacing "
                                                    f"{need} candidate(s) with the failure reasons attached..."}
            try:
                run = await agent.propose(prompt, need, constraints, feedback=feedback, exclude=tried)
            except Exception as e:  # noqa: BLE001
                log.exception("agent failed")
                if agent.mode == "offline-demo":
                    yield {"type": "error", "content": f"Agent error: {e.__class__.__name__}: {e}"}
                    break
                # Keep the demo alive: same tools and same guardrail, offline planner.
                agent = get_fallback_agent()
                yield {"type": "status", "content": f"Gemini unavailable ({e.__class__.__name__}) — "
                                                    "falling back to the offline planner for this run..."}
                run = await agent.propose(prompt, need, constraints, feedback=feedback, exclude=tried)
            if attempt == 0:
                yield {"type": "status", "content": f"Agent used {', '.join(dict.fromkeys(run.tool_calls)) or 'no tools'}"
                                                    f" · {len(run.context_items)} context items retrieved"}
            if not run.candidates:
                yield {"type": "status", "content": "Agent returned no candidates."}
                attempt += 1
                continue
            yield {"type": "status", "content": f"Scoring {len(run.candidates)} candidate(s) through the 3-layer guardrail..."}

            g0 = time.perf_counter()
            results = await eval_harness.evaluate_many(
                run.candidates, run.context_items, constraints, client=client,
                extra_exclusions=[d["title"] for d in delivered],
            )
            guard_ms += (time.perf_counter() - g0) * 1000

            failed = []
            for r in results:
                db.log_eval(run_id, attempt, r)
                title = r["candidate"].get("title") or "?"
                tried.append(title)
                if r["passed"] and len(delivered) < n:
                    delivered.append(r["candidate"])
                    scores.append(r["guardrail_score"])
                    yield {"type": "recommendation", "data": r["candidate"],
                           "guardrail_score": r["guardrail_score"], "verified_source": r["verified_source"],
                           "verification_id": r["verification_id"], "attempt": attempt,
                           "layers": {k: v["score"] for k, v in r["layers"].items()},
                           "cited": r["layers"]["groundedness"].get("cited")}
                elif not r["passed"]:
                    failed.append(r)
                    log.warning("Guardrail intercepted %s: %s", title, r["reasons"])

            if failed:
                intercepted.extend(failed)
                feedback = [eval_harness.failure_feedback(r) for r in failed]
                retrying = attempt < config.MAX_RETRIES and len(delivered) < n
                noun = "title" if len(failed) == 1 else "titles"
                yield {"type": "eval_alert",
                       "content": f"Intercepted {len(failed)} unverified {noun} — "
                                  + ("auto-replacing..." if retrying else "retry budget exhausted."),
                       "intercepted": [{"title": r["candidate"].get("title"), "type": r["candidate"].get("type"),
                                        "guardrail_score": r["guardrail_score"], "reasons": r["reasons"]}
                                       for r in failed]}
            attempt += 1
    finally:
        total_ms = (time.perf_counter() - t_start) * 1000
        db.finish_run(run_id, total_ms=total_ms, guardrail_ms=guard_ms, delivered=len(delivered),
                      intercepted=len(intercepted), attempts=attempt)
        if own_client:
            await client.aclose()

    yield {"type": "done", "summary": {
        "run_id": run_id, "mode": agent.mode, "requested": n, "delivered": len(delivered),
        "intercepted": len(intercepted), "attempts": attempt,
        "avg_guardrail_score": round(sum(scores) / len(scores), 3) if scores else 0.0,
        "total_ms": round(total_ms, 1), "guardrail_ms": round(guard_ms, 1),
        "intercepted_titles": [r["candidate"].get("title") for r in intercepted],
    }}
