"""Versioned own tables (source of truth for local_taxonomy.db), read from packaged CSVs.

The simulation presets and the experience rules read these directly so the engine works before the
SQLite database is built; ``scripts/build_taxonomy.py`` loads the same files into the DB.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import cache
from importlib import resources

SEED_TABLES = (
    "industry",
    "stage",
    "stage_isco",
    "role_category",
    "role_category_isco",
    "role_stage_map",
    "keyword",
    "experience_rule",
    "rule_constant",
    "employment_weight",
    "industry_suggestion_weight",
    "heading_lexicon",
)

RULE_SETS = ("off-v1", "mild-v1", "steep-v1")


@cache
def load(table: str) -> tuple[dict[str, str], ...]:
    if table not in SEED_TABLES:
        raise KeyError(f"unknown seed table {table!r}")
    text = resources.files("proebezeit.data.seed").joinpath(f"{table}.csv").read_text("utf-8")
    return tuple(dict(row) for row in csv.DictReader(text.splitlines()))


@dataclass(frozen=True)
class StageRow:
    stage_id: str
    industry_id: str
    label_en: str
    position: int
    is_default: bool
    pen: str


def stages(industry_id: str) -> list[StageRow]:
    rows = [
        StageRow(
            stage_id=r["id"],
            industry_id=r["industry_id"],
            label_en=r["label_en"],
            position=int(r["position"]),
            is_default=r["is_default"] == "1",
            pen=r["pen"],
        )
        for r in load("stage")
        if r["industry_id"] == industry_id
    ]
    if not rows:
        raise KeyError(f"unknown industry {industry_id!r}")
    return sorted(rows, key=lambda s: s.position)


def industries() -> list[str]:
    return [r["id"] for r in load("industry")]


@dataclass(frozen=True)
class Band:
    min_months: int
    max_months: int | None
    factor_milli: int


def bands(rule_set: str) -> list[Band]:
    out = [
        Band(
            int(r["min_months"]),
            int(r["max_months"]) if r["max_months"] else None,
            int(r["factor_milli"]),
        )
        for r in load("experience_rule")
        if r["rule_set"] == rule_set
    ]
    if not out:
        raise KeyError(f"unknown rule set {rule_set!r}")
    return sorted(out, key=lambda b: b.min_months)


def rule_constants(rule_set: str) -> tuple[int, int]:
    """(novice_factor_milli, eligible_min_months)."""
    for r in load("rule_constant"):
        if r["rule_set"] == rule_set:
            return int(r["novice_factor_milli"]), int(r["eligible_min_months"])
    raise KeyError(f"unknown rule set {rule_set!r}")


def factor_for_months(months: int, rule_set: str) -> int:
    """Speed factor x1000 for documented months (below 1000 = faster)."""
    if months < 0:
        raise ValueError("months must be >= 0")
    for b in bands(rule_set):
        if months >= b.min_months and (b.max_months is None or months <= b.max_months):
            return b.factor_milli
    raise ValueError(f"no band for {months} months in {rule_set}")
