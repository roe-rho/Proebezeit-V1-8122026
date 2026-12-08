"""Synthetic gold-set generator (skeleton).

Pipeline (docs/07 section 3):
1. ``build_career`` turns a career path (ESCO occupations) into labelled entries — deterministic per seed.
2. A NON-Qwen ``CVWriter`` renders CV text from the labels (stub interface here; Phase 7 plugs a model in).
3. ``locate_labels`` checks every label appears in the text and records its line numbers;
   a CV with any missing label is discarded.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

FORBIDDEN_WRITER_PREFIXES = ("qwen",)  # the writer must differ from the model under test


@dataclass(frozen=True)
class CareerStep:
    occupation_uri: str
    title: str
    employer: str
    start_ym: tuple[int, int]
    end_ym: tuple[int, int] | None  # None = ongoing
    employment_type: str = "full_time"


@dataclass(frozen=True)
class SyntheticCV:
    cv_id: str
    language: str
    steps: tuple[CareerStep, ...]
    text: str = ""
    label_lines: dict[str, tuple[int, int]] = field(default_factory=dict)


class CVWriter(Protocol):
    model_name: str

    def write(self, steps: Sequence[CareerStep], language: str, layout: str) -> str: ...


def build_career(
    path: Sequence[tuple[str, str]],
    employers: Sequence[str],
    seed: int,
    start_year: int = 2012,
    reference_ym: tuple[int, int] = (2026, 11),
) -> list[CareerStep]:
    """Consecutive, non-overlapping steps for (occupation_uri, title) pairs; the last is ongoing."""
    if not path:
        raise ValueError("career path is empty")
    rng = random.Random(seed)
    y, m = start_year, rng.randint(1, 12)
    steps: list[CareerStep] = []
    for i, (uri, title) in enumerate(path):
        if (y, m) > reference_ym:
            break
        last = i == len(path) - 1
        length = rng.randint(6, 48)
        end_index = y * 12 + (m - 1) + length - 1
        end = (end_index // 12, end_index % 12 + 1)
        if last or end >= reference_ym:
            steps.append(CareerStep(uri, title, rng.choice(list(employers)), (y, m), None))
            break
        steps.append(CareerStep(uri, title, rng.choice(list(employers)), (y, m), end))
        nxt = end_index + 1 + rng.randint(0, 3)  # optional gap, never shown as a penalty
        y, m = nxt // 12, nxt % 12 + 1
    return steps


def check_writer(writer: CVWriter) -> None:
    if writer.model_name.lower().startswith(FORBIDDEN_WRITER_PREFIXES):
        raise ValueError("synthetic CV text must be written by a non-Qwen model")


def locate_labels(text: str, steps: Sequence[CareerStep]) -> dict[str, tuple[int, int]] | None:
    """Map 'i.title' / 'i.employer' to (line, line); None if any label is missing (discard CV)."""
    lines = text.splitlines()
    found: dict[str, tuple[int, int]] = {}
    for i, s in enumerate(steps):
        for key, value in (("title", s.title), ("employer", s.employer)):
            hit = next((n for n, line in enumerate(lines, 1) if value in line), None)
            if hit is None:
                return None
            found[f"{i}.{key}"] = (hit, hit)
    return found


def generate(
    cv_id: str,
    path: Sequence[tuple[str, str]],
    employers: Sequence[str],
    writer: CVWriter,
    seed: int,
    language: str = "de",
    layout: str = "one_column",
) -> SyntheticCV | None:
    check_writer(writer)
    steps = tuple(build_career(path, employers, seed))
    text = writer.write(steps, language, layout)
    labels = locate_labels(text, steps)
    if labels is None:
        return None
    return SyntheticCV(cv_id, language, steps, text, labels)
