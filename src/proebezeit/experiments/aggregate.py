"""CRN-paired comparison of an arm against its baseline (docs/07 section 2, DECISION_LOG D9).

For each measure: relative difference of means ``(mean_arm - mean_base) / mean_base`` over the runs
where both arms drained, with a percentile bootstrap CI that resamples run indices (pairs stay
together). The verdict compares the CI with the minimum meaningful difference (MMD):

- ``better`` / ``worse``: the whole CI lies beyond the MMD in that direction,
- ``negligible``: the whole CI lies inside (-MMD, +MMD),
- ``inconclusive``: anything else; ``undefined`` when the baseline mean is 0.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from proebezeit.models.sim import Outcome, RunMetrics

Verdict = Literal["better", "worse", "negligible", "inconclusive", "undefined"]
BOOT_SEED = 20261208


@dataclass(frozen=True)
class Measure:
    name: str
    higher_is_better: bool
    mmd: float  # relative, 0.05 = 5 %


MEASURES: tuple[Measure, ...] = (
    Measure("d_cfd", False, 0.05),  # H5
    Measure("throughput_per_h", True, 0.05),  # H6
    Measure("s_up", False, 0.05),  # H7
    Measure("lead_p85", False, 0.05),
    Measure("freeze_h", False, 0.10),
)


@dataclass(frozen=True)
class Comparison:
    measure: str
    base_mean: float
    arm_mean: float
    rel: float
    ci: tuple[float, float]
    mmd: float
    verdict: Verdict


@dataclass(frozen=True)
class ArmResult:
    arm_id: str
    n_runs: int
    n_pairs: int  # runs where arm and baseline both drained
    outcomes: dict[str, int]
    comparisons: dict[str, Comparison] = field(default_factory=dict)
    s_up_pp: float = float("nan")  # absolute difference in percentage points


def outcome_counts(runs: Sequence[RunMetrics]) -> dict[str, int]:
    c = Counter(m.outcome.value for m in runs)
    return {o.value: c.get(o.value, 0) for o in Outcome}


def paired_rel_ci(
    base: np.ndarray, arm: np.ndarray, n_boot: int = 2000, alpha: float = 0.05,
    seed: int = BOOT_SEED, chunk: int = 250,
) -> tuple[float, float, float]:  # fmt: skip
    """(rel, lo, hi) of the relative difference of means; NaN when the base mean is 0."""
    if base.shape != arm.shape or base.size == 0:
        raise ValueError("need equal, non-empty paired samples")
    mb = float(base.mean())
    if mb == 0.0:
        return float("nan"), float("nan"), float("nan")
    rel = (float(arm.mean()) - mb) / mb
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for start in range(0, n_boot, chunk):
        k = min(chunk, n_boot - start)
        idx = rng.integers(0, base.size, size=(k, base.size))
        b, a = base[idx].mean(axis=1), arm[idx].mean(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            out[start : start + k] = (a - b) / b
    lo, hi = np.nanquantile(out, [alpha / 2, 1 - alpha / 2])
    return rel, float(lo), float(hi)


def verdict(lo: float, hi: float, mmd: float, higher_is_better: bool) -> Verdict:
    if np.isnan(lo) or np.isnan(hi):
        return "undefined"
    if -mmd < lo and hi < mmd:
        return "negligible"
    good_lo, good_hi = (lo, hi) if higher_is_better else (-hi, -lo)
    if good_lo > mmd:
        return "better"
    if good_hi < -mmd:
        return "worse"
    return "inconclusive"


def compare(
    arm_id: str, base: Sequence[RunMetrics], arm: Sequence[RunMetrics], n_boot: int = 2000
) -> ArmResult:
    if len(base) != len(arm):
        raise ValueError("arms must have the same number of runs (same seeds)")
    for b, a in zip(base, arm, strict=True):
        if b.seed != a.seed:
            raise ValueError("runs are not paired by seed")
    pairs = [
        (b, a) for b, a in zip(base, arm, strict=True)
        if b.outcome == Outcome.DRAINED and a.outcome == Outcome.DRAINED
    ]  # fmt: skip
    comps: dict[str, Comparison] = {}
    s_up_pp = float("nan")
    if pairs:
        for ms in MEASURES:
            bv = np.array([getattr(b, ms.name) for b, _ in pairs], dtype=float)
            av = np.array([getattr(a, ms.name) for _, a in pairs], dtype=float)
            rel, lo, hi = paired_rel_ci(bv, av, n_boot=n_boot)
            comps[ms.name] = Comparison(
                ms.name, float(bv.mean()), float(av.mean()), rel, (lo, hi), ms.mmd,
                verdict(lo, hi, ms.mmd, ms.higher_is_better),
            )  # fmt: skip
        s_up_pp = 100.0 * (comps["s_up"].arm_mean - comps["s_up"].base_mean)
    return ArmResult(arm_id, len(arm), len(pairs), outcome_counts(arm), comps, s_up_pp)


def bottleneck(base: Sequence[RunMetrics]) -> str | None:
    """Stage with the highest mean utilisation in the baseline (drained runs)."""
    drained = [m for m in base if m.outcome == Outcome.DRAINED]
    if not drained:
        return None
    stages = list(drained[0].stage_util)
    means = {s: float(np.mean([m.stage_util[s] for m in drained])) for s in stages}
    return max(stages, key=lambda s: (means[s], -stages.index(s)))
