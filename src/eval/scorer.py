"""Hungarian matching of predicted vs gold CV entries and per-field P/R/F1.

Matching cost = 1 - IoU of line ranges; pairs below ``min_iou`` are unmatched (FP + FN).
See docs/07_evaluation_protocol.md section 5.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment  # type: ignore[import-untyped,unused-ignore]

FIELDS: tuple[str, ...] = (
    "title_lines",
    "employer_lines",
    "start_ym",
    "end_ym",
    "entry_type",
    "role_category_id",
    "esco_occupation_id",
)


@dataclass(frozen=True)
class Entry:
    """One CV entry (gold or predicted). ``fields`` holds normalised values."""

    line_start: int
    line_end: int
    fields: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.line_start < 1 or self.line_end < self.line_start:
            raise ValueError(f"invalid line range {self.line_start}-{self.line_end}")


@dataclass(frozen=True)
class PRF:
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def __add__(self, other: PRF) -> PRF:
        return PRF(self.tp + other.tp, self.fp + other.fp, self.fn + other.fn)


def iou(a: Entry, b: Entry) -> float:
    """Intersection over union of two inclusive line ranges."""
    inter = min(a.line_end, b.line_end) - max(a.line_start, b.line_start) + 1
    if inter <= 0:
        return 0.0
    union = max(a.line_end, b.line_end) - min(a.line_start, b.line_start) + 1
    return inter / union


def match(
    pred: Sequence[Entry], gold: Sequence[Entry], min_iou: float = 0.5
) -> list[tuple[int, int]]:
    """Return (pred_index, gold_index) pairs from an optimal assignment with IoU >= min_iou."""
    if not pred or not gold:
        return []
    cost = np.array([[1.0 - iou(p, g) for g in gold] for p in pred])
    rows, cols = linear_sum_assignment(cost)
    return [
        (int(r), int(c)) for r, c in zip(rows, cols, strict=True) if 1.0 - cost[r, c] >= min_iou
    ]


@dataclass(frozen=True)
class CVScore:
    entries: PRF
    fields: dict[str, PRF]


def score_cv(
    pred: Sequence[Entry],
    gold: Sequence[Entry],
    fields: Sequence[str] = FIELDS,
    min_iou: float = 0.5,
) -> CVScore:
    """Entry-level and per-field counts for one CV.

    A field is a TP when the matched pair has equal values and the gold value is set;
    a wrong predicted value counts as FP and FN; unmatched entries count their set fields
    as FP (pred) or FN (gold).
    """
    pairs = match(pred, gold, min_iou)
    entry_prf = PRF(tp=len(pairs), fp=len(pred) - len(pairs), fn=len(gold) - len(pairs))
    counts = {f: PRF(0, 0, 0) for f in fields}
    matched_p = {p for p, _ in pairs}
    matched_g = {g for _, g in pairs}
    for p, g in pairs:
        for f in fields:
            pv, gv = pred[p].fields.get(f), gold[g].fields.get(f)
            if gv is None and pv is None:
                continue
            if pv == gv:
                counts[f] += PRF(1, 0, 0)
            else:
                counts[f] += PRF(0, int(pv is not None), int(gv is not None))
    for i, e in enumerate(pred):
        if i not in matched_p:
            for f in fields:
                if e.fields.get(f) is not None:
                    counts[f] += PRF(0, 1, 0)
    for i, e in enumerate(gold):
        if i not in matched_g:
            for f in fields:
                if e.fields.get(f) is not None:
                    counts[f] += PRF(0, 0, 1)
    return CVScore(entries=entry_prf, fields=counts)


def macro_field_f1(score: CVScore) -> float:
    """Unweighted mean F1 over fields that have any gold or predicted value."""
    used = [prf.f1 for prf in score.fields.values() if prf.tp + prf.fp + prf.fn > 0]
    return sum(used) / len(used) if used else 0.0
