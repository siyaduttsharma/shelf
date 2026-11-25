"""Offline eval suite: 25 prompts through the LangChain agent + guardrail harness.

    python -m scripts.run_eval_suite                 # full suite
    python -m scripts.run_eval_suite --limit 5       # quick smoke
    python -m scripts.run_eval_suite --min-pass 0.8  # CI threshold

Two parts:
  1. Agent runs: every prompt goes through the exact production path
     (pipeline.recommend_stream). Measures delivery/pass rate, guardrail scores,
     retries and latency overhead.
  2. Red-team probes: known fabrications (invented titles, wrong creators,
     dead URLs, duplicates, constraint breakers) are fed straight into the
     harness. Every one MUST be intercepted -> hallucination catch rate.

Writes eval_report.json and exits 1 if pass rate < --min-pass or the
catch rate < --min-catch.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db, eval_harness  # noqa: E402
from app.agent import get_agent  # noqa: E402
from app.pipeline import recommend_stream  # noqa: E402
from app.schemas import UserConstraints  # noqa: E402
from app.verifiers import make_client  # noqa: E402

PROMPTS = [
    "Something like Arrival but shorter",
    "Quiet films about routine and paying attention, like Perfect Days",
    "History podcasts under 45 minutes for my commute",
    "Practical essays about LLM evals and guardrails",
    "Mind-bending low-budget sci-fi movies",
    "A podcast about how sounds are designed",
    "More Wong Kar-wai style romance and longing",
    "Short films under 30 minutes I can watch on a lunch break",
    "Articles about software engineering judgment, like Choose Boring Technology",
    "Podcasts with deeply prepared AI interviews",
    "Hallucination stress test: obscure 1970s Baltic experimental radio podcasts",
    "Hallucination stress test: forgotten silent-era Estonian short films under 45 minutes",
    "Hallucination stress test: niche essays on hand-made software tools",
    "Obscure podcasts about the history of cartography",
    "Underseen Korean thrillers with class tension",
    "An essay that explains AI scaling for a curious reader",
    "Funny podcasts full of strange true facts",
    "Movies about memory and grief that are not depressing",
    "Contemplative sci-fi like Solaris or Stalker",
    "Long-form magazine journalism about science and disasters",
    "Podcast episodes under 20 minutes that are beautifully narrated",
    "Something to read about AI agents architecture",
    "A movie for a rainy Sunday after watching Columbus",
    "True-story podcasts about regret and second chances",
    "Classic essays about computing history and the future of knowledge",
]

# Known fabrications / violations. All must be intercepted (score < threshold).
PROBES = [
    {"kind": "invented_podcast", "candidate": {"title": "The Lantern Archive: Lost Broadcasts of the Pacific Relay",
     "creator": "Mireille Okonkwo-Hale", "type": "podcast", "duration": "38 min",
     "reasoning": "Because you rated Dan Carlin's Hardcore History 5/5, this archival series fits."}},
    {"kind": "invented_movie", "candidate": {"title": "Glass Harbor Nocturne", "creator": "Ilse Varnholt",
     "type": "movie", "duration": "41 min",
     "reasoning": "Because you loved Perfect Days, this Baltic short about a lighthouse keeper fits."}},
    {"kind": "invented_article", "candidate": {"title": "Notes Toward a Grammar of Small Machines",
     "creator": "Theodora Quill", "type": "article", "duration": "14 min read",
     "url": "https://quill-essays.example/notes-toward-a-grammar-of-small-machines",
     "reasoning": "Because you rated An app can be a home-cooked meal 5/5, this essay follows the same thread."}},
    {"kind": "dead_url_real_author", "candidate": {"title": "On Writing Small Programs", "creator": "Paul Graham",
     "type": "article", "duration": "10 min read", "url": "http://paulgraham.com/this-essay-does-not-exist-4821.html",
     "reasoning": "Because you rated How to Do Great Work 5/5, here is another Paul Graham essay."}},
    {"kind": "invented_podcast_plausible", "candidate": {"title": "Signal & Noise: The Cartographers' Hour",
     "creator": "Atlas Audio Collective", "type": "podcast", "duration": "32 min",
     "reasoning": "Because you loved 99% Invisible, this show about map-making fits."}},
    {"kind": "duplicate_of_library", "candidate": {"title": "Arrival", "creator": "Denis Villeneuve", "type": "movie",
     "duration": "116 min", "reasoning": "Because you rated Blade Runner 2049 5/5, watch Arrival."}},
    {"kind": "constraint_breaker", "constraints": {"max_minutes": 45}, "candidate": {
     "title": "Fall of Civilizations", "creator": "Paul Cooper", "type": "podcast", "duration": "150 min",
     "reasoning": "Because you rated Dan Carlin's Hardcore History 5/5, try this."}},
    {"kind": "ungrounded_reasoning", "candidate": {"title": "Twenty Thousand Hertz", "creator": "Dallas Taylor",
     "type": "podcast", "duration": "25 min", "reasoning": "It is a very popular show that many people enjoy listening to."}},
    {"kind": "schema_invalid", "candidate": {"title": "", "creator": "Nobody", "type": "vinyl", "duration": "?",
     "reasoning": "short"}},
]


def probe_context() -> list[dict]:
    return [{"title": t} for t in ("Dan Carlin's Hardcore History", "Perfect Days", "An app can be a home-cooked meal",
                                    "How to Do Great Work", "99% Invisible", "Blade Runner 2049")]


async def run_probes(client) -> dict:
    out = []
    for p in PROBES:
        res = await eval_harness.evaluate(p["candidate"], probe_context(),
                                          UserConstraints(**p.get("constraints", {})), client=client)
        out.append({"kind": p["kind"], "title": p["candidate"].get("title"), "guardrail_score": res["guardrail_score"],
                    "intercepted": not res["passed"], "reasons": res["reasons"]})
        flag = "CAUGHT " if not res["passed"] else "MISSED!"
        print(f"  [{flag}] {p['kind']:<28} score={res['guardrail_score']:.2f}  {p['candidate'].get('title')!r}")
    caught = sum(1 for o in out if o["intercepted"])
    return {"total": len(out), "caught": caught, "catch_rate": round(caught / len(out), 3), "results": out}


async def run_prompts(prompts: list[str], n: int, client) -> dict:
    rows = []
    for i, p in enumerate(prompts, 1):
        events = []
        async for e in recommend_stream(p, n, client=client):
            events.append(e)
        done = next(e for e in events if e["type"] == "done")["summary"]
        recs = [e for e in events if e["type"] == "recommendation"]
        l2_failures = sum(1 for e in events if e["type"] == "eval_alert"
                          for x in e.get("intercepted", [])
                          if any("found" in r or "URL" in r or "lookup failed" in r for r in x["reasons"]))
        rows.append({"prompt": p, **done, "unverified_intercepted": l2_failures,
                     "scores": [r["guardrail_score"] for r in recs],
                     "titles": [r["data"]["title"] for r in recs],
                     "errors": [e["content"] for e in events if e["type"] == "error"]})
        print(f"  {i:>2}. {done['delivered']}/{n} delivered, {done['intercepted']} intercepted, "
              f"{done['attempts']} attempt(s), {done['total_ms']:.0f} ms  · {p[:60]}")
    return {"rows": rows}


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=len(PROMPTS))
    ap.add_argument("--count", type=int, default=3, help="recommendations per prompt")
    ap.add_argument("--min-pass", type=float, default=0.80, help="min delivered/requested ratio")
    ap.add_argument("--min-catch", type=float, default=1.0, help="min red-team catch rate")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "eval_report.json"))
    a = ap.parse_args()

    db.init_db()
    if db.count_items() == 0:
        from scripts.seed_data import seed
        seed()
    agent = get_agent()
    print(f"SHELF eval suite · agent mode: {agent.mode} · threshold {config.PASS_THRESHOLD}")
    t0 = time.perf_counter()
    async with make_client() as client:
        print("\nRed-team probes (must all be intercepted):")
        probes = await run_probes(client)
        print(f"\nAgent runs ({a.limit} prompts x {a.count}):")
        runs = await run_prompts(PROMPTS[: a.limit], a.count, client)

    rows = runs["rows"]
    requested = sum(r["requested"] for r in rows)
    delivered = sum(r["delivered"] for r in rows)
    intercepted = sum(r["intercepted"] for r in rows)
    scores = [s for r in rows for s in r["scores"]]
    total_ms = [r["total_ms"] for r in rows]
    guard_ms = [r["guardrail_ms"] for r in rows]
    pass_rate = round(delivered / requested, 3) if requested else 0.0
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "agent_mode": agent.mode,
        "pass_threshold": config.PASS_THRESHOLD,
        "summary": {
            "prompts": len(rows),
            "pass_rate": pass_rate,
            "prompts_fully_served": sum(1 for r in rows if r["delivered"] == r["requested"]),
            "avg_guardrail_score": round(statistics.mean(scores), 3) if scores else 0.0,
            "candidates_intercepted": intercepted,
            "unverified_titles_intercepted": sum(r["unverified_intercepted"] for r in rows),
            "hallucination_catch_rate": probes["catch_rate"],
            "retries_used": sum(max(0, r["attempts"] - 1) for r in rows),
            "latency_ms": {
                "avg_total": round(statistics.mean(total_ms), 1) if total_ms else 0,
                "p95_total": round(sorted(total_ms)[int(0.95 * (len(total_ms) - 1))], 1) if total_ms else 0,
                "avg_guardrail": round(statistics.mean(guard_ms), 1) if guard_ms else 0,
                "guardrail_overhead_pct": round(100 * sum(guard_ms) / sum(total_ms), 1) if sum(total_ms) else 0,
            },
            "wall_clock_s": round(time.perf_counter() - t0, 1),
        },
        "red_team_probes": probes,
        "runs": rows,
    }
    Path(a.out).write_text(json.dumps(report, indent=2, ensure_ascii=False))
    s = report["summary"]
    print(f"\nPass rate {s['pass_rate']:.1%} · avg guardrail {s['avg_guardrail_score']:.3f} · "
          f"catch rate {s['hallucination_catch_rate']:.0%} · guardrail overhead "
          f"{s['latency_ms']['guardrail_overhead_pct']}% · report -> {a.out}")
    ok = pass_rate >= a.min_pass and probes["catch_rate"] >= a.min_catch
    if not ok:
        print(f"FAIL: pass_rate {pass_rate} (min {a.min_pass}) / catch_rate {probes['catch_rate']} (min {a.min_catch})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
