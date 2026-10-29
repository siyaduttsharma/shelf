from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

MediaType = Literal["movie", "podcast", "article"]


class Recommendation(BaseModel):
    """One structured recommendation produced by the LangChain agent."""

    title: str = Field(min_length=1, description="Exact official title of the movie, podcast show, or article.")
    creator: str = Field(min_length=1, description="Director (movie), host or network (podcast), or author (article).")
    type: MediaType
    duration: str = Field(description="Runtime or typical episode length / reading time, e.g. '112 min', '35 min', '12 min read'.")
    reasoning: str = Field(min_length=20, description="Why this fits. MUST name at least one item from the retrieved library or local context by its exact title.")
    cover_url: str = Field(default="", description="Leave empty unless certain; SHELF fills artwork from the verifying source.")
    url: str = Field(default="", description="For articles: the exact canonical URL. Optional for other types.")


class RecommendationList(BaseModel):
    recommendations: list[Recommendation]


class LogMediaRequest(BaseModel):
    title: str = Field(min_length=1)
    creator: str = Field(min_length=1)
    type: MediaType
    rating: int = Field(ge=1, le=5)
    notes: str = ""
    consumed_at: Optional[str] = Field(default=None, validate_default=True)
    cover_url: str = ""

    @field_validator("consumed_at")
    @classmethod
    def _date(cls, v: Optional[str]) -> str:
        if not v:
            return date.today().isoformat()
        date.fromisoformat(v[:10])
        return v[:10]


class UserConstraints(BaseModel):
    max_minutes: Optional[int] = None
    types: list[MediaType] = Field(default_factory=list)

    def describe(self) -> str:
        parts = []
        if self.types:
            parts.append("only " + "/".join(self.types) + "s")
        if self.max_minutes:
            parts.append(f"duration under {self.max_minutes} minutes")
        return ", ".join(parts) or "none"


_TIME = re.compile(
    r"(?:under|less than|shorter than|below|max(?:imum)?|at most|<)\s*(\d+(?:\.\d+)?)\s*(h|hr|hrs|hours?|m|mins?|minutes?)\b",
    re.I,
)
_TYPE_WORDS: dict[str, MediaType] = {
    "movie": "movie", "movies": "movie", "film": "movie", "films": "movie",
    "podcast": "podcast", "podcasts": "podcast", "episode": "podcast", "listen": "podcast",
    "article": "article", "articles": "article", "essay": "article", "essays": "article", "read": "article",
}


_NUM_WORDS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())}
_NUM_WORDS.update({"fifteen": "15", "twenty": "20", "thirty": "30", "forty": "40", "forty-five": "45",
                   "fifty": "50", "sixty": "60", "ninety": "90"})


def _normalise_numbers(text: str) -> str:
    """'under two hours' -> 'under 2 hours', 'under half an hour' -> 'under 30 minutes'."""
    t = re.sub(r"\bhalf an? hour\b", "30 minutes", text, flags=re.I)
    t = re.sub(r"\ban hour and a half\b", "90 minutes", t, flags=re.I)
    t = re.sub(r"\b(an?) (hour)\b", r"1 \2", t, flags=re.I)
    return re.sub(r"\b(" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")\b",
                  lambda m: _NUM_WORDS[m.group(1).lower()], t, flags=re.I)


def parse_constraints(prompt: str) -> UserConstraints:
    max_minutes = None
    m = _TIME.search(_normalise_numbers(prompt))
    if m:
        val, unit = float(m.group(1)), m.group(2).lower()
        max_minutes = int(val * 60) if unit.startswith("h") else int(val)
    words = re.findall(r"[a-z]+", prompt.lower())
    types: list[MediaType] = []
    for w in words:
        t = _TYPE_WORDS.get(w)
        if t and t not in types:
            types.append(t)
    return UserConstraints(max_minutes=max_minutes, types=types)


_DUR = re.compile(r"(\d+(?:\.\d+)?)\s*(h|hr|hrs|hours?|m|mins?|minutes?)?", re.I)


def duration_minutes(text: str) -> Optional[int]:
    """'1h 52m' -> 112, '35 min' -> 35, '12 min read' -> 12. None if unparseable."""
    if not text:
        return None
    total, found = 0.0, False
    for val, unit in _DUR.findall(text):
        found = True
        unit = (unit or "m").lower()
        total += float(val) * (60 if unit.startswith("h") else 1)
    return int(round(total)) if found else None
