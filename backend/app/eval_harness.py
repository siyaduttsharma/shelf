"""Automated 3-layer guardrail gate. Every agent candidate is scored here
before it can reach the user.

    guardrail_score = 0.30 * L1  +  0.50 * L2  +  0.20 * L3

    L1  Schema, duplicate & constraint check   (all-or-nothing: 1.0 or 0.0)
    L2  Live existence verification             (0-1 match confidence from the live source)
    L3  Reasoning groundedness                  (0-1: does the reasoning cite a retrieved item?)

A candidate is delivered only if guardrail_score >= PASS_THRESHOLD (0.85).
Note the arithmetic: failing L1 caps the score at 0.70 and an unverifiable
title caps it at 0.50, so neither a duplicate nor a hallucination can pass.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Iterable

import httpx
from pydantic import ValidationError
from rapidfuzz import fuzz

from . import config, db, verifiers
from .schemas import Recommendation, UserConstraints, duration_minutes

WEIGHTS = {"schema_duplicate_constraint": 0.30, "existence": 0.50, "groundedness": 0.20}
DUPLICATE_MIN = 90  # rapidfuzz score at/above which a title counts as already logged


# ------------------------------------------------------------------ layer 1
def layer1(candidate: dict[str, Any], constraints: UserConstraints,
           library: Iterable[tuple[str, str, str]], extra_exclusions: Iterable[str] = ()) -> dict[str, Any]:
    checks = {"schema": False, "not_duplicate": False, "constraints": False}
    reasons: list[str] = []
    try:
        rec = Recommendation.model_validate(candidate)
        checks["schema"] = True
    except ValidationError as e:
        errs = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
        return {"score": 0.0, "checks": checks, "reasons": [f"Schema invalid: {errs}"]}

    title = rec.title.lower()
    dup = None
    for lt, lc, ltype in library:
        if ltype == rec.type and fuzz.token_sort_ratio(title, lt.lower()) >= DUPLICATE_MIN:
            dup = f"'{lt}' is already in your library"
            break
    for ex in extra_exclusions:
        if fuzz.token_sort_ratio(title, ex.lower()) >= DUPLICATE_MIN:
            dup = f"'{ex}' was already recommended in this session"
            break
    if dup:
        reasons.append(f"Duplicate: {dup}")
    else:
        checks["not_duplicate"] = True

    violations = []
    if constraints.types and rec.type not in constraints.types:
        violations.append(f"type '{rec.type}' not in requested {constraints.types}")
    if constraints.max_minutes:
        mins = duration_minutes(rec.duration)
        if mins is None:
            violations.append(f"duration '{rec.duration}' unparseable for a <{constraints.max_minutes}m limit")
        elif mins >= constraints.max_minutes:
            violations.append(f"duration {mins}m exceeds limit of <{constraints.max_minutes}m")
    if violations:
        reasons.append("Constraint violated: " + "; ".join(violations))
    else:
        checks["constraints"] = True

    return {"score": 1.0 if all(checks.values()) else 0.0, "checks": checks, "reasons": reasons}


# ------------------------------------------------------------------ layer 3
def layer3(reasoning: str, context_items: list[dict[str, Any]]) -> dict[str, Any]:
    text = (reasoning or "").lower()
    best, best_title = 0.0, None
    for it in context_items:
        title = (it.get("title") or "").strip()
        if len(title) < 3:
            continue
        s = fuzz.partial_ratio(title.lower(), text) / 100
        if s > best:
            best, best_title = s, title
    score = round(best, 3) if best >= 0.85 else 0.0
    return {
        "score": score,
        "cited": best_title if score else None,
        "reasons": [] if score else ["Reasoning does not reference any retrieved library/MCP item"],
    }


# ------------------------------------------------------------------ gate
async def evaluate(candidate: dict[str, Any], context_items: list[dict[str, Any]],
                   constraints: UserConstraints, *, client: httpx.AsyncClient,
                   library: list[tuple[str, str, str]] | None = None,
                   extra_exclusions: Iterable[str] = ()) -> dict[str, Any]:
    t0 = time.perf_counter()
    library = library if library is not None else db.library_titles()
    l1 = layer1(candidate, constraints, library, extra_exclusions)

    if l1["checks"]["schema"]:
        v = await verifiers.verify(client, candidate)
    else:
        v = verifiers.VerificationResult(False, "skipped", reason="Skipped: schema invalid")
    l2 = {"score": v.confidence if v.verified else 0.0, "source": v.source,
          "verification_id": v.verification_id, "reasons": [v.reason] if v.reason else []}

    l3 = layer3(candidate.get("reasoning", ""), context_items)

    score = round(WEIGHTS["schema_duplicate_constraint"] * l1["score"]
                  + WEIGHTS["existence"] * l2["score"]
                  + WEIGHTS["groundedness"] * l3["score"], 3)
    passed = score >= config.PASS_THRESHOLD

    delivered = dict(candidate)
    if v.verified and v.canonical.get("cover_url"):
        # Never trust model-supplied artwork: use the verifying source's.
        delivered["cover_url"] = v.canonical["cover_url"]
    if candidate.get("type") == "article" and v.canonical.get("url"):
        delivered["url"] = v.canonical["url"]
    if candidate.get("type") == "podcast" and v.canonical.get("url") and not delivered.get("url"):
        delivered["url"] = v.canonical["url"]

    return {
        "candidate": delivered,
        "guardrail_score": score,
        "passed": passed,
        "verified_source": v.source if v.verified else None,
        "verification_id": v.verification_id,
        "layers": {
            "schema_duplicate_constraint": {"weight": 0.30, **l1},
            "existence": {"weight": 0.50, **l2},
            "groundedness": {"weight": 0.20, **l3},
        },
        "reasons": l1["reasons"] + l2["reasons"] + l3["reasons"],
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }


async def evaluate_many(candidates: list[dict[str, Any]], context_items: list[dict[str, Any]],
                        constraints: UserConstraints, *, client: httpx.AsyncClient,
                        extra_exclusions: Iterable[str] = ()) -> list[dict[str, Any]]:
    library = db.library_titles()
    excl = list(extra_exclusions)
    # Candidates within one batch must not duplicate each other either.
    batch_excl = []
    tasks = []
    for c in candidates:
        tasks.append(evaluate(c, context_items, constraints, client=client, library=library,
                              extra_exclusions=excl + batch_excl))
        if c.get("title"):
            batch_excl.append(c["title"])
    return await asyncio.gather(*tasks)


def failure_feedback(result: dict[str, Any]) -> str:
    c = result["candidate"]
    return (f"REJECTED '{c.get('title')}' ({c.get('type')}) — guardrail_score {result['guardrail_score']:.2f} "
            f"< {config.PASS_THRESHOLD}. Reasons: {' | '.join(result['reasons']) or 'low score'}")
