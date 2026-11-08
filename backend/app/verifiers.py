"""Layer 2 live existence verifiers (anti-hallucination).

  podcast -> Apple Podcasts Search API (public, no key)
  movie   -> TMDB (if TMDB_API_KEY) else Wikipedia's public API
  article -> HTTP HEAD (200 OK), plus a light page-title match when the page is fetchable

Each verifier returns a VerificationResult with a 0-1 confidence and, when it
finds the item, canonical metadata (real cover art, canonical title).
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx
from rapidfuzz import fuzz

from . import config

TITLE_MATCH_MIN = 0.85


@dataclass
class VerificationResult:
    verified: bool
    source: str
    confidence: float = 0.0
    verification_id: Optional[str] = None
    canonical: dict[str, Any] = field(default_factory=dict)
    reason: str = ""


def _norm(s: str) -> str:
    s = html.unescape(s or "").lower()
    s = re.sub(r"\(.*?\)", " ", s)  # drop "(2016 film)", "(Podcast)"
    s = re.sub(r"[^a-z0-9& ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_FILLER = {"the", "a", "an", "podcast", "show", "with", "and", "&"}


def title_similarity(claimed: str, actual: str) -> float:
    """Asymmetric on purpose. A claimed title that fits inside the real one
    ("Hardcore History" -> "Dan Carlin's Hardcore History") is fine; a claimed
    title that ADDS words the real one lacks ("Signal & Noise: The
    Cartographers' Hour" vs "Signal & Noise") is how hallucinations look, so
    it only gets plain whole-string similarity."""
    a, b = _norm(claimed), _norm(actual)
    if not a or not b:
        return 0.0
    base = max(fuzz.ratio(a, b), fuzz.token_sort_ratio(a, b))
    claimed_tokens = set(a.split()) - _FILLER
    actual_tokens = set(b.split())
    if claimed_tokens and claimed_tokens <= actual_tokens:
        base = max(base, fuzz.token_set_ratio(a, b) * 0.97)
    return base / 100


def creator_similarity(claimed: str, actual: str) -> float:
    a, b = _norm(claimed), _norm(actual)
    if not a or not b:
        return 1.0  # nothing to compare against: do not penalise
    return max(fuzz.token_set_ratio(a, b), fuzz.partial_ratio(a, b)) / 100


def _confidence(t_sim: float, c_sim: float, mismatch_factor: float) -> float:
    """Title similarity, discounted when the creator does not match.

    mismatch_factor is per media type: a wrong director is a hallucination
    (0.5 -> L2 <= 0.5 -> fails the gate), while Apple often lists a podcast's
    network instead of its host, so a podcast mismatch is flagged but softer (0.8).
    """
    factor = (0.9 + 0.1 * c_sim) if c_sim >= 0.8 else mismatch_factor
    return round(min(1.0, t_sim * factor), 3)


def _why(e: Exception) -> str:
    """Short failure reason that keeps the HTTP status code when there is one."""
    if isinstance(e, httpx.HTTPStatusError):
        return f"HTTP {e.response.status_code}"
    return e.__class__.__name__


async def _get_with_backoff(client: httpx.AsyncClient, url: str, *, params: dict, tries: int = 3) -> httpx.Response:
    """GET that waits and retries on HTTP 429 (Wikipedia rate-limits bursts)."""
    import asyncio

    for attempt in range(tries):
        r = await client.get(url, params=params)
        if r.status_code != 429 or attempt == tries - 1:
            return r
        retry_after = r.headers.get("retry-after", "")
        await asyncio.sleep(min(float(retry_after), 5.0) if retry_after.isdigit() else 0.8 * 2 ** attempt)
    return r


def make_client(transport: httpx.AsyncBaseTransport | None = None) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=config.HTTP_TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": config.USER_AGENT},
        transport=transport,
    )


# ----------------------------------------------------------------- podcasts
async def verify_podcast(client: httpx.AsyncClient, title: str, creator: str) -> VerificationResult:
    src = "Apple Podcasts"
    try:
        r = await client.get(
            "https://itunes.apple.com/search",
            params={"term": title, "media": "podcast", "entity": "podcast", "limit": 15},
        )
        r.raise_for_status()
        results = r.json().get("results", [])
    except Exception as e:  # noqa: BLE001
        return VerificationResult(False, src, reason=f"Apple Podcasts lookup failed: {_why(e)}")
    best, best_t, best_c = None, 0.0, 0.0
    for res in results:
        t = title_similarity(title, res.get("collectionName", ""))
        c = creator_similarity(creator, res.get("artistName", ""))
        if (t, c) > (best_t, best_c):
            best, best_t, best_c = res, t, c
    if not best or best_t < TITLE_MATCH_MIN:
        return VerificationResult(False, src, reason=f"No podcast titled '{title}' found on Apple Podcasts")
    conf = _confidence(best_t, best_c, mismatch_factor=0.8)
    reason = "" if best_c >= 0.8 else f"Creator mismatch: Apple lists '{best.get('artistName')}'"
    return VerificationResult(
        True, src, conf, f"itunes:{best.get('collectionId')}",
        {"title": best.get("collectionName"), "creator": best.get("artistName"),
         "cover_url": best.get("artworkUrl600") or best.get("artworkUrl100", ""),
         "url": best.get("collectionViewUrl", "")},
        reason,
    )


# ------------------------------------------------------------------- movies
async def verify_movie_tmdb(client: httpx.AsyncClient, title: str, creator: str) -> VerificationResult:
    src = "TMDB"
    key = config.TMDB_API_KEY
    headers, params = {}, {"query": title, "include_adult": "false"}
    if len(key) > 40:  # v4 read-access token
        headers["Authorization"] = f"Bearer {key}"
    else:
        params["api_key"] = key
    try:
        r = await client.get("https://api.themoviedb.org/3/search/movie", params=params, headers=headers)
        r.raise_for_status()
        results = r.json().get("results", [])[:8]
    except Exception as e:  # noqa: BLE001
        return VerificationResult(False, src, reason=f"TMDB lookup failed: {_why(e)}")
    scored = sorted(((title_similarity(title, m.get("title", "")), m) for m in results),
                    key=lambda x: (-x[0], -(x[1].get("popularity") or 0)))
    if not scored or scored[0][0] < TITLE_MATCH_MIN:
        return VerificationResult(False, src, reason=f"No film titled '{title}' found on TMDB")
    t_sim, movie = scored[0]
    directors: list[str] = []
    try:
        cr = await client.get(f"https://api.themoviedb.org/3/movie/{movie['id']}/credits",
                              params={k: v for k, v in params.items() if k == "api_key"}, headers=headers)
        directors = [c["name"] for c in cr.json().get("crew", []) if c.get("job") == "Director"]
    except Exception:  # noqa: BLE001 - credits are a bonus signal
        pass
    c_sim = max((creator_similarity(creator, d) for d in directors), default=1.0)
    poster = movie.get("poster_path")
    return VerificationResult(
        True, src, _confidence(t_sim, c_sim, mismatch_factor=0.5), f"tmdb:{movie['id']}",
        {"title": movie.get("title"), "creator": ", ".join(directors),
         "cover_url": f"https://image.tmdb.org/t/p/w500{poster}" if poster else "",
         "year": (movie.get("release_date") or "")[:4]},
        "" if c_sim >= 0.8 else f"Director mismatch: TMDB lists {', '.join(directors)}",
    )


async def verify_movie_wikipedia(client: httpx.AsyncClient, title: str, creator: str) -> VerificationResult:
    """Clean fallback verifier when no TMDB key is configured."""
    src = "Wikipedia"
    try:
        r = await _get_with_backoff(
            client,
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "format": "json", "generator": "search",
                    "gsrsearch": f"{title} film {creator}", "gsrlimit": 6,
                    "prop": "pageimages|description", "piprop": "thumbnail", "pithumbsize": 500,
                    "pilicense": "any"},  # film posters are non-free images
        )
        r.raise_for_status()
        pages = list((r.json().get("query") or {}).get("pages", {}).values())
    except Exception as e:  # noqa: BLE001
        return VerificationResult(False, src, reason=f"Wikipedia lookup failed: {_why(e)}")
    best, best_key = None, (0.0, 0.0)
    for p in pages:
        desc = (p.get("description") or "").lower()
        if "film" not in desc and "movie" not in desc:
            continue
        t = title_similarity(title, p.get("title", ""))
        m = re.search(r"\bby (.+)$", desc)
        c = creator_similarity(creator, m.group(1)) if m else 1.0
        if (t, c) > best_key:
            best, best_key = p, (t, c)
    if not best or best_key[0] < TITLE_MATCH_MIN:
        return VerificationResult(False, src, reason=f"No film titled '{title}' found on Wikipedia")
    t_sim, c_sim = best_key
    return VerificationResult(
        True, src, _confidence(t_sim, c_sim, mismatch_factor=0.5), f"wiki:{best.get('pageid')}",
        {"title": re.sub(r"\s*\(.*?\)\s*$", "", best.get("title", "")),
         "description": best.get("description"),
         "cover_url": (best.get("thumbnail") or {}).get("source", "")},
        "" if c_sim >= 0.8 else f"Director mismatch: Wikipedia says '{best.get('description')}'",
    )


async def verify_movie(client: httpx.AsyncClient, title: str, creator: str) -> VerificationResult:
    if config.TMDB_API_KEY:
        return await verify_movie_tmdb(client, title, creator)
    return await verify_movie_wikipedia(client, title, creator)


# ----------------------------------------------------------------- articles
_META = re.compile(r'<meta[^>]+(?:property|name)=["\'](og:title|og:image|twitter:image)["\'][^>]*content=["\']([^"\']+)', re.I)
_META_REV = re.compile(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\'](og:title|og:image|twitter:image)', re.I)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def _page_meta(text: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    for k, v in _META.findall(text):
        meta.setdefault(k.lower(), html.unescape(v))
    for v, k in _META_REV.findall(text):
        meta.setdefault(k.lower(), html.unescape(v))
    m = _TITLE.search(text)
    if m:
        meta.setdefault("title", html.unescape(re.sub(r"\s+", " ", m.group(1)).strip()))
    return meta


async def verify_article(client: httpx.AsyncClient, title: str, creator: str, url: str) -> VerificationResult:
    src = "HTTP HEAD"
    if not url or not url.startswith(("http://", "https://")):
        return VerificationResult(False, src, reason="Article has no URL to verify")
    try:
        head = await client.head(url)
        status = head.status_code
        if status in (403, 405, 501):  # some servers refuse HEAD; confirm with a GET
            async with client.stream("GET", url) as g:
                status = g.status_code
    except Exception as e:  # noqa: BLE001
        return VerificationResult(False, src, reason=f"URL unreachable ({e.__class__.__name__}): {url}")
    if status != 200:
        return VerificationResult(False, src, reason=f"URL returned HTTP {status}: {url}")

    # HEAD 200 proves the URL exists. Try to confirm it is the claimed article.
    canonical: dict[str, Any] = {"url": str(head.url)}
    conf = 0.8
    try:
        async with client.stream("GET", url) as g:
            chunk = b""
            async for part in g.aiter_bytes():
                chunk += part
                if len(chunk) > 200_000:
                    break
        meta = _page_meta(chunk.decode("utf-8", "replace"))
        page_title = meta.get("og:title") or meta.get("title", "")
        t_sim = max(title_similarity(title, page_title),
                    fuzz.partial_ratio(_norm(title), _norm(page_title)) / 100 if page_title else 0)
        canonical |= {"title": page_title, "cover_url": meta.get("og:image") or meta.get("twitter:image", "")}
        conf = 1.0 if t_sim >= TITLE_MATCH_MIN else 0.8
    except Exception:  # noqa: BLE001 - HEAD result stands
        pass
    return VerificationResult(True, src, conf, f"http200:{httpx.URL(url).host}", canonical,
                              "" if conf == 1.0 else "URL is live but page title did not clearly match")


async def verify(client: httpx.AsyncClient, rec: dict[str, Any]) -> VerificationResult:
    t = rec.get("type")
    if t == "podcast":
        return await verify_podcast(client, rec["title"], rec["creator"])
    if t == "movie":
        return await verify_movie(client, rec["title"], rec["creator"])
    if t == "article":
        return await verify_article(client, rec["title"], rec["creator"], rec.get("url", ""))
    return VerificationResult(False, "none", reason=f"Unknown media type {t!r}")
