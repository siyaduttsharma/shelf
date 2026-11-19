"""Seed SHELF with a realistic single-user library (~80 items) plus local MCP context.

    python -m scripts.seed_data                    # (re)seed shelf.db from the cached covers
    python -m scripts.seed_data --resolve-covers   # look up real cover art first (network)

Cover art comes from the same public sources the guardrail uses (Apple
Podcasts artwork, TMDB/Wikipedia posters, the article's own og:image) and is
cached in data/covers.json so deploys don't depend on those lookups.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db, rag  # noqa: E402

COVERS_PATH = config.DATA_DIR / "covers.json"

# (title, creator, rating, notes)
MOVIES = [
    ("Arrival", "Denis Villeneuve", 5, "Language as time travel. The heptapod logograms still live in my head. Jóhannsson's score."),
    ("Blade Runner 2049", "Denis Villeneuve", 5, "Slow, huge, lonely. Deakins' orange Las Vegas haze. Joi subplot hits harder on rewatch."),
    ("Spirited Away", "Hayao Miyazaki", 5, "Comfort film. The train across the flooded sea is the most peaceful scene ever animated."),
    ("Parasite", "Bong Joon-ho", 5, "Tonal shifts are perfect; the staircase geography is the whole thesis."),
    ("In the Mood for Love", "Wong Kar-wai", 5, "Restraint as romance. Corridors, qipaos, Yumeji's Theme on loop."),
    ("Her", "Spike Jonze", 4, "Gentle, warm sci-fi about intimacy and software. Feels more relevant every year."),
    ("Ex Machina", "Alex Garland", 4, "Tight chamber thriller about AI and manipulation. Great production design."),
    ("The Grand Budapest Hotel", "Wes Anderson", 4, "Melancholy under the symmetry. Ralph Fiennes is a delight."),
    ("Everything Everywhere All at Once", "Daniel Kwan, Daniel Scheinert", 5, "Chaotic and then devastating. The rock scene wrecked me."),
    ("Moonlight", "Barry Jenkins", 5, "Three chapters, one breath. Color and close-ups doing emotional work."),
    ("Mad Max: Fury Road", "George Miller", 4, "Pure kinetic cinema. Almost no dialogue needed."),
    ("The Social Network", "David Fincher", 4, "Sorkin dialogue plus Reznor score. Ambition as tragedy."),
    ("Eternal Sunshine of the Spotless Mind", "Michel Gondry", 5, "Memory and heartbreak; practical effects that feel like dreaming."),
    ("Portrait of a Lady on Fire", "Céline Sciamma", 5, "The gaze, the final shot at the concert. Quiet and burning."),
    ("Drive My Car", "Ryusuke Hamaguchi", 5, "Three hours that felt like one. Grief, theatre, long drives."),
    ("Past Lives", "Celine Song", 5, "In-yun. The two-minute wait at the end is unbearable in the best way."),
    ("The Godfather", "Francis Ford Coppola", 4, "Classic for a reason; the baptism montage."),
    ("Interstellar", "Christopher Nolan", 4, "Big emotions, bigger organ. Docking scene still thrilling."),
    ("Lost in Translation", "Sofia Coppola", 4, "Tokyo jet-lag melancholy. Want more films that feel like 3am in a hotel."),
    ("Before Sunrise", "Richard Linklater", 5, "Just two people talking while walking Vienna. Perfect."),
    ("Paterson", "Jim Jarmusch", 4, "A week in the life of a bus-driver poet. Routine as art."),
    ("Annihilation", "Alex Garland", 4, "Shimmer is unsettling and beautiful. The bear scene."),
    ("Perfect Days", "Wim Wenders", 5, "Toilets, cassettes, komorebi. The best movie about a quiet life."),
    ("Children of Men", "Alfonso Cuarón", 5, "Long takes as dread. Hopeful in the bleakest way."),
    ("Oppenheimer", "Christopher Nolan", 4, "Courtroom half is the real thriller."),
    ("Dune: Part Two", "Denis Villeneuve", 4, "Scale and brutalism. Sandworm riding sequence."),
    ("Aftersun", "Charlotte Wells", 5, "Under Pressure scene. Memory reconstructed from camcorder footage."),
    ("Columbus", "Kogonada", 4, "Modernist architecture and two people in limbo. Every frame a photograph."),
    ("Spider-Man: Into the Spider-Verse", "Bob Persichetti, Peter Ramsey, Rodney Rothman", 5, "Animation that looks like a comic come alive."),
    ("The Zone of Interest", "Jonathan Glazer", 4, "Horror entirely in the sound design. Hard to shake."),
]

PODCASTS = [
    ("Dan Carlin's Hardcore History", "Dan Carlin", 5, "Blueprint for Armageddon on a road trip. Wish episodes were shorter for commutes."),
    ("99% Invisible", "Roman Mars", 5, "Design stories about the built world. My favorite commute listen."),
    ("Radiolab", "WNYC Studios", 4, "Science storytelling with great sound design."),
    ("Reply All", "Gimlet", 5, "The Case of the Missing Hit is perfect radio."),
    ("Serial", "Serial Productions", 4, "Season one started it all for me."),
    ("This American Life", "This American Life", 4, "Reliable weekend listening."),
    ("Song Exploder", "Hrishikesh Hirway", 5, "Musicians breaking down one song. Short and tight, ~20 min."),
    ("Acquired", "Ben Gilbert and David Rosenthal", 4, "Company histories. Long but worth it; the TSMC episode."),
    ("Hard Fork", "The New York Times", 4, "Weekly tech news with personality."),
    ("Decoder with Nilay Patel", "The Verge", 4, "CEO interviews about structure and decisions."),
    ("Latent Space: The AI Engineer Podcast", "swyx + Alessio", 4, "Practical AI engineering; evals and agents episodes."),
    ("Conversations with Tyler", "Mercatus Center at George Mason University", 4, "Idiosyncratic interviews; never know where it goes."),
    ("The Ezra Klein Show", "New York Times Opinion", 4, "Long-form ideas. The AI episodes were great."),
    ("Revisionist History", "Pushkin Industries", 3, "Some episodes great, some stretch."),
    ("Darknet Diaries", "Jack Rhysider", 5, "True stories from the dark side of the internet. Social engineering eps are the best."),
    ("Huberman Lab", "Scicomm Media", 2, "Too long, too many supplements."),
    ("Planet Money", "NPR", 4, "Economics in 20 minutes. Perfect length."),
    ("The Daily", "The New York Times", 3, "Habit more than love."),
    ("Freakonomics Radio", "Freakonomics Radio + Stitcher", 3, "Fine background listening."),
    ("Invisibilia", "NPR", 4, "Invisible forces shaping behavior; beautiful production."),
    ("Criminal", "Vox Media Podcast Network", 4, "Phoebe Judge's voice. Short, humane true crime."),
    ("The Rest Is History", "Goalhanger", 4, "Two historians bantering; light but smart."),
    ("Dwarkesh Podcast", "Dwarkesh Patel", 5, "Deeply prepared interviews on AI and history."),
    ("Blank Check with Griffin & David", "Blank Check", 3, "Fun for director deep-dives but very long."),
    ("The Big Picture", "The Ringer", 4, "Movie talk; good for finding what to watch next."),
]

ARTICLES = [
    ("How to Do Great Work", "Paul Graham", 5, "Curiosity, delight, and the desire to do something impressive.", "http://paulgraham.com/greatwork.html"),
    ("The Bitter Lesson", "Rich Sutton", 5, "Compute beats cleverness. Short and sharp.", "http://www.incompleteideas.net/IncIdeas/BitterLesson.html"),
    ("Meditations on Moloch", "Scott Alexander", 4, "Coordination failures as a god. Long but unforgettable.", "https://slatestarcodex.com/2014/07/30/meditations-on-moloch/"),
    ("ChatGPT Is a Blurry JPEG of the Web", "Ted Chiang", 5, "Best metaphor for LLMs I've read.", "https://www.newyorker.com/tech/annals-of-technology/chatgpt-is-a-blurry-jpeg-of-the-web"),
    ("Choose Boring Technology", "Dan McKinley", 5, "Innovation tokens. I quote this at work constantly.", "https://mcfunley.com/choose-boring-technology"),
    ("An app can be a home-cooked meal", "Robin Sloan", 5, "Software for four people. Lovely.", "https://www.robinsloan.com/notes/home-cooked-app/"),
    ("Falsehoods Programmers Believe About Names", "Patrick McKenzie", 4, "Every item is a bug I've shipped.", "https://www.kalzumeus.com/2010/06/17/falsehoods-programmers-believe-about-names/"),
    ("Things You Should Never Do, Part I", "Joel Spolsky", 4, "Never rewrite from scratch.", "https://www.joelonsoftware.com/2000/04/06/things-you-should-never-do-part-i/"),
    ("1,000 True Fans", "Kevin Kelly", 4, "Creator economics before the term existed.", "https://kk.org/thetechnium/1000-true-fans/"),
    ("Software 2.0", "Andrej Karpathy", 4, "Neural nets as the new code.", "https://karpathy.medium.com/software-2-0-a64152b37c35"),
    ("A Recipe for Training Neural Networks", "Andrej Karpathy", 5, "Become one with the data.", "https://karpathy.github.io/2019/04/25/recipe/"),
    ("Understanding LSTM Networks", "Christopher Olah", 4, "The diagrams taught me more than any course.", "https://colah.github.io/posts/2015-08-Understanding-LSTMs/"),
    ("The Illustrated Transformer", "Jay Alammar", 5, "Visual explanation of attention I keep sending people.", "https://jalammar.github.io/illustrated-transformer/"),
    ("LLM Powered Autonomous Agents", "Lilian Weng", 5, "The canonical agents overview: planning, memory, tools.", "https://lilianweng.github.io/posts/2023-06-23-agent/"),
    ("Patterns for Building LLM-based Systems & Products", "Eugene Yan", 5, "Evals, RAG, guardrails. Basically the SHELF design doc.", "https://eugeneyan.com/writing/llm-patterns/"),
    ("Your AI Product Needs Evals", "Hamel Husain", 5, "Look at your data; unit tests for LLMs.", "https://hamel.dev/blog/posts/evals/"),
    ("Building A Generative AI Platform", "Chip Huyen", 4, "Guardrails, routers, caches: the whole stack.", "https://huyenchip.com/2024/07/25/genai-platform.html"),
    ("Get your work recognized: write a brag document", "Julia Evans", 4, "Practical, kind career advice.", "https://jvns.ca/blog/brag-documents/"),
    ("You and Your Research", "Richard Hamming", 5, "Work on important problems. Open doors.", "https://www.cs.virginia.edu/~robins/YouAndYourResearch.html"),
    ("As We May Think", "Vannevar Bush", 4, "The memex in 1945. Prophetic.", "https://www.theatlantic.com/magazine/archive/1945/07/as-we-may-think/303881/"),
    ("The Checklist", "Atul Gawande", 4, "Simple tools prevent complex failures.", "https://www.newyorker.com/magazine/2007/12/10/the-checklist"),
    ("The Really Big One", "Kathryn Schulz", 5, "Terrifying, beautifully structured science writing.", "https://www.newyorker.com/magazine/2015/07/20/the-earthquake-that-will-devastate-the-pacific-northwest"),
    ("Is Google Making Us Stupid?", "Nicholas Carr", 3, "Dated but the attention argument holds.", "https://www.theatlantic.com/magazine/archive/2008/07/is-google-making-us-stupid/306868/"),
    ("Maker's Schedule, Manager's Schedule", "Paul Graham", 4, "Why meetings wreck afternoons.", "http://www.paulgraham.com/makersschedule.html"),
    ("Fast", "Patrick Collison", 4, "A list of things built quickly. Inspiring.", "https://patrickcollison.com/fast"),
]

# Local MCP context: things saved for later (NOT consumed yet).
BOOKMARKS = [
    ("Stalker", "Andrei Tarkovsky", "movie", "", "Friend said: if you loved Annihilation, watch this.", "2026-11-28"),
    ("Twenty Thousand Hertz", "Dallas Taylor", "podcast", "", "Sound-design podcast, from 99% Invisible fans thread.", "2026-11-20"),
    ("The Scaling Hypothesis", "Gwern Branwen", "article", "https://gwern.net/scaling-hypothesis", "Long. Weekend read.", "2026-11-12"),
    ("Chungking Express", "Wong Kar-wai", "movie", "", "More Wong Kar-wai after In the Mood for Love.", "2026-10-30"),
    ("Building effective agents", "Anthropic", "article", "https://www.anthropic.com/research/building-effective-agents", "For the agent architecture talk.", "2026-10-21"),
]


def library_items() -> list[dict]:
    start = date(2026, 11, 30)
    out: list[dict] = []
    rows = ([(t, c, "movie", r, n, "") for t, c, r, n in MOVIES]
            + [(t, c, "podcast", r, n, "") for t, c, r, n in PODCASTS]
            + [(t, c, "article", r, n, u) for t, c, r, n, u in ARTICLES])
    # Interleave consumption dates so the library feels lived-in.
    for i, (t, c, typ, r, n, u) in enumerate(rows):
        day = start - timedelta(days=(i * 37) % 365)
        out.append({"title": t, "creator": c, "type": typ, "rating": r, "notes": n,
                    "consumed_at": day.isoformat(), "url": u})
    return out


# ------------------------------------------------------------- cover lookup
async def _resolve_covers(items: list[dict]) -> dict[str, str]:
    from app import verifiers

    covers = json.loads(COVERS_PATH.read_text()) if COVERS_PATH.exists() else {}
    sem = asyncio.Semaphore(4)
    async with verifiers.make_client() as client:
        async def one(it: dict) -> None:
            key = f"{it['type']}::{it['title']}"
            if covers.get(key):
                return
            async with sem:
                if it["type"] == "article":
                    v = await verifiers.verify_article(client, it["title"], it["creator"], it["url"])
                else:
                    v = await verifiers.verify(client, it)
            if v.verified and v.canonical.get("cover_url"):
                covers[key] = v.canonical["cover_url"]
                print(f"  ✓ {key}")
            else:
                print(f"  · {key}: {v.reason or 'no artwork'}")

        await asyncio.gather(*(one(it) for it in items))
    COVERS_PATH.write_text(json.dumps(dict(sorted(covers.items())), indent=1, ensure_ascii=False))
    return covers


# ------------------------------------------------------------- local context
def build_local_context() -> None:
    root = config.LOCAL_CONTEXT_DIR
    root.mkdir(parents=True, exist_ok=True)
    path = root / "local_bookmarks.db"
    path.unlink(missing_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE bookmarks (title TEXT, creator TEXT, type TEXT, url TEXT, note TEXT, saved_at TEXT)")
    conn.executemany("INSERT INTO bookmarks VALUES (?,?,?,?,?,?)", BOOKMARKS)
    conn.commit()
    conn.close()


def seed(resolve_covers: bool = False, embed: bool = True) -> int:
    items = library_items()
    if resolve_covers:
        print("Resolving cover art from live sources...")
        covers = asyncio.run(_resolve_covers(items))
    else:
        covers = json.loads(COVERS_PATH.read_text()) if COVERS_PATH.exists() else {}

    config.DB_PATH.unlink(missing_ok=True)
    db.init_db()
    for it in items:
        it["cover_url"] = covers.get(f"{it['type']}::{it['title']}", "")
        db.insert_item(it)
    build_local_context()
    rag.invalidate()
    if embed:
        n = rag.ensure_embeddings()
        print(f"Embedded {n} items with {rag.get_embedder().name}")
    with_art = sum(1 for it in items if it["cover_url"])
    print(f"Seeded {len(items)} items ({with_art} with cover art) into {config.DB_PATH}")
    return len(items)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--resolve-covers", action="store_true", help="look up real cover art (network)")
    ap.add_argument("--no-embed", action="store_true", help="skip embedding (done lazily at startup)")
    a = ap.parse_args()
    seed(resolve_covers=a.resolve_covers, embed=not a.no_embed)
