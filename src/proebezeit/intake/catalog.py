"""Role categories, their keywords and their stages, read from the versioned seed tables.

A category counts as *verified* for an entry only when one of its keywords (de or en) occurs in the
cited text as a whole word, compared case-folded after NFC (docs/02 RV-04, DECISION_LOG C4).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from functools import cache

from proebezeit.data import tables

NONE = "none"


@dataclass(frozen=True)
class Category:
    id: str
    label_en: str
    label_de: str
    pen: str
    keywords: tuple[str, ...]
    stages: tuple[str, ...]


def fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


@cache
def categories() -> tuple[Category, ...]:
    kws: dict[str, list[str]] = {}
    for r in tables.load("keyword"):
        kws.setdefault(r["role_category_id"], []).append(fold(r["keyword"]))
    stages: dict[str, list[str]] = {}
    for r in tables.load("role_stage_map"):
        stages.setdefault(r["role_category_id"], []).append(r["stage_id"])
    return tuple(
        Category(
            id=r["id"], label_en=r["label_en"], label_de=r["label_de"], pen=r["pen"],
            keywords=tuple(sorted(set(kws.get(r["id"], [])), key=lambda k: (-len(k), k))),
            stages=tuple(stages.get(r["id"], [])),
        )
        for r in tables.load("role_category")
    )  # fmt: skip


@cache
def by_id() -> dict[str, Category]:
    return {c.id: c for c in categories()}


@cache
def _pattern(keyword: str) -> re.Pattern[str]:
    # German feminine/plural endings keep the match: Entwickler, Entwicklerin, Entwicklerinnen
    return re.compile(rf"(?<!\w){re.escape(keyword)}(?:in|innen|s)?(?!\w)")


def keyword_hit(category_id: str, text: str) -> str | None:
    """The first keyword of the category found in ``text`` (whole word), or None."""
    cat = by_id().get(category_id)
    if cat is None:
        return None
    t = fold(text)
    for kw in cat.keywords:
        if _pattern(kw).search(t):
            return kw
    return None


def best_category(text: str) -> str | None:
    """Category with the longest keyword hit in ``text`` (ties: table order). Rules extractor only."""
    best: tuple[int, int, str] | None = None
    for order, cat in enumerate(categories()):
        kw = keyword_hit(cat.id, text)
        if kw is not None:
            score = (len(kw), -order, cat.id)
            if best is None or score > best:
                best = score
    return None if best is None else best[2]


@cache
def tables_sha256() -> str:
    """Hash over every seed table that shapes a profile (stands in for the taxonomy DB hash, B24)."""
    h = hashlib.sha256()
    for name in tables.SEED_TABLES:
        h.update(name.encode())
        for row in tables.load(name):
            h.update(repr(sorted(row.items())).encode("utf-8"))
    return h.hexdigest()
