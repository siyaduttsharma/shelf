"""Guardrail + verifier tests with mocked HTTP (no network, no API keys)."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["SHELF_OFFLINE"] = "1"

from app import config, eval_harness, verifiers  # noqa: E402
from app.mcp_context import LocalContextServer, MCPLocalContextClient, ScopeError  # noqa: E402
from app.schemas import UserConstraints, duration_minutes, parse_constraints  # noqa: E402

ITUNES = {"results": [
    {"collectionName": "Twenty Thousand Hertz", "artistName": "Dallas Taylor", "collectionId": 1,
     "artworkUrl600": "https://is1-ssl.mzstatic.com/a.jpg", "collectionViewUrl": "https://podcasts.apple.com/x"},
    {"collectionName": "Signal & Noise", "artistName": "Podcaster", "collectionId": 2},
]}
WIKI = {"query": {"pages": {
    "1": {"pageid": 1, "title": "Stalker (1979 film)", "description": "1979 film directed by Andrei Tarkovsky",
          "thumbnail": {"source": "https://upload.wikimedia.org/stalker.jpg"}},
    "2": {"pageid": 2, "title": "S.T.A.L.K.E.R.", "description": "Video game series"},
}}}
ARTICLE_HTML = ('<html><head><title>Choose Boring Technology</title>'
                '<meta property="og:image" content="https://mcfunley.com/og.png"></head></html>')


def handler(request: httpx.Request) -> httpx.Response:
    host, path = request.url.host, request.url.path
    if host == "itunes.apple.com":
        term = request.url.params["term"].lower()
        hits = [r for r in ITUNES["results"] if any(w in r["collectionName"].lower() for w in term.split())]
        return httpx.Response(200, json={"results": hits})
    if host == "en.wikipedia.org":
        q = request.url.params["gsrsearch"].lower()
        return httpx.Response(200, json=WIKI if "stalker" in q else {"batchcomplete": ""})
    if host == "api.themoviedb.org":
        if path.endswith("/credits"):
            return httpx.Response(200, json={"crew": [{"job": "Director", "name": "Denis Villeneuve"}]})
        q = request.url.params["query"].lower()
        res = [{"id": 329865, "title": "Arrival", "poster_path": "/p.jpg", "release_date": "2016-11-11"}] if q == "arrival" else []
        return httpx.Response(200, json={"results": res})
    if host == "mcfunley.com":
        return httpx.Response(200, text=ARTICLE_HTML if request.method == "GET" else "")
    return httpx.Response(404)


def client() -> httpx.AsyncClient:
    return verifiers.make_client(httpx.MockTransport(handler))


def run(coro):
    return asyncio.run(coro)


CTX = [{"title": "99% Invisible"}, {"title": "Annihilation"}, {"title": "Arrival"}]
LIB = [("Arrival", "Denis Villeneuve", "movie"), ("99% Invisible", "Roman Mars", "podcast")]


def evaluate(cand, constraints=None, ctx=CTX, lib=LIB):
    async def go():
        async with client() as c:
            return await eval_harness.evaluate(cand, ctx, constraints or UserConstraints(), client=c, library=lib)
    return run(go())


def test_real_podcast_passes_with_canonical_cover():
    r = evaluate({"title": "Twenty Thousand Hertz", "creator": "Dallas Taylor", "type": "podcast", "duration": "25 min",
                  "reasoning": "Because you love 99% Invisible, this sound-design show fits."})
    assert r["passed"] and r["guardrail_score"] == 1.0
    assert r["verified_source"] == "Apple Podcasts"
    assert r["candidate"]["cover_url"].startswith("https://is1-ssl.mzstatic.com")


def test_invented_subtitle_on_real_show_is_caught():
    r = evaluate({"title": "Signal & Noise: The Cartographers' Hour", "creator": "Atlas Audio", "type": "podcast",
                  "duration": "30 min", "reasoning": "Because you love 99% Invisible, a map show."})
    assert not r["passed"] and r["layers"]["existence"]["score"] == 0


def test_movie_wikipedia_fallback(monkeypatch):
    monkeypatch.setattr(config, "TMDB_API_KEY", "")
    r = evaluate({"title": "Stalker", "creator": "Andrei Tarkovsky", "type": "movie", "duration": "161 min",
                  "reasoning": "Because you rated Annihilation 4/5, Tarkovsky's Zone is its ancestor."})
    assert r["passed"] and r["verified_source"] == "Wikipedia"
    assert r["candidate"]["cover_url"].endswith("stalker.jpg")


def test_movie_wrong_director_fails(monkeypatch):
    monkeypatch.setattr(config, "TMDB_API_KEY", "")
    r = evaluate({"title": "Stalker", "creator": "Christopher Nolan", "type": "movie", "duration": "161 min",
                  "reasoning": "Because you rated Annihilation 4/5, watch this."})
    assert not r["passed"]


def test_movie_tmdb_and_duplicate(monkeypatch):
    monkeypatch.setattr(config, "TMDB_API_KEY", "k" * 32)
    r = evaluate({"title": "Arrival", "creator": "Denis Villeneuve", "type": "movie", "duration": "116 min",
                  "reasoning": "Because you loved Annihilation, here is Arrival."})
    assert r["verified_source"] == "TMDB"
    assert not r["passed"] and r["layers"]["schema_duplicate_constraint"]["score"] == 0  # already in library
    assert r["guardrail_score"] == pytest.approx(0.7)


def test_article_head_200_and_title_match():
    r = evaluate({"title": "Choose Boring Technology", "creator": "Dan McKinley", "type": "article",
                  "duration": "12 min read", "url": "https://mcfunley.com/choose-boring-technology",
                  "reasoning": "Because you rated Arrival highly and like clear thinking, read this."})
    assert r["passed"] and r["layers"]["existence"]["score"] == 1.0
    assert r["candidate"]["cover_url"] == "https://mcfunley.com/og.png"


def test_article_404_is_hallucination():
    r = evaluate({"title": "A Fake Essay", "creator": "Someone", "type": "article", "duration": "5 min read",
                  "url": "https://nowhere.test/fake", "reasoning": "Because you rated Arrival 5/5, read this."})
    assert not r["passed"] and r["guardrail_score"] <= 0.5


def test_constraint_and_groundedness():
    r = evaluate({"title": "Twenty Thousand Hertz", "creator": "Dallas Taylor", "type": "podcast", "duration": "50 min",
                  "reasoning": "Because you love 99% Invisible, this fits."}, UserConstraints(max_minutes=45))
    assert not r["passed"] and "Constraint" in r["reasons"][0]
    r = evaluate({"title": "Twenty Thousand Hertz", "creator": "Dallas Taylor", "type": "podcast", "duration": "25 min",
                  "reasoning": "A very popular show many people enjoy."})
    assert not r["passed"] and r["guardrail_score"] == pytest.approx(0.8)


def test_parse_constraints_and_duration():
    c = parse_constraints("History podcasts under 45 minutes")
    assert c.max_minutes == 45 and c.types == ["podcast"]
    assert parse_constraints("films under 2 hours").max_minutes == 120
    assert parse_constraints("Something like Arrival, but under two hours").max_minutes == 120
    assert parse_constraints("a podcast under half an hour").max_minutes == 30
    assert parse_constraints("less than an hour please").max_minutes == 60
    assert parse_constraints("one great film").max_minutes is None
    assert duration_minutes("1h 52m") == 112 and duration_minutes("12 min read") == 12


def test_mcp_is_scoped_and_read_only(tmp_path):
    (tmp_path / "reading_list.json").write_text(json.dumps([{"title": "Klara and the Sun"}]))
    srv = LocalContextServer(tmp_path)
    cli = MCPLocalContextClient(srv)
    assert {r["name"] for r in cli.list_resources()} == {"local_bookmarks_db", "audio_notes_directory", "reading_list.json"}
    assert cli.search("klara")[0]["title"] == "Klara and the Sun"
    with pytest.raises(RuntimeError):
        cli.read_resource("mcp://local/../../etc/passwd")
    with pytest.raises(ScopeError):
        srv._scoped(tmp_path / ".." / "secret")
