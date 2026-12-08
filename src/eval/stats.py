"""Statistics for H1-H7: bootstrap CIs, paired permutation, McNemar, Holm.

All functions take an explicit seed (CLAUDE.md: fixed random seed).
"""

from __future__ import annotations

from collections.abc import Sequence
from math import comb

import numpy as np

DEFAULT_SEED = 20261208


def bootstrap_ci(
    values: Sequence[float],
    n_resamples: int = 10_000,
    alpha: float = 0.05,
    seed: int = DEFAULT_SEED,
) -> tuple[float, float, float]:
    """Percentile bootstrap CI of the mean over per-CV values. Returns (mean, lo, hi)."""
    x = np.asarray(values, dtype=float)
    if x.size == 0:
        raise ValueError("bootstrap_ci needs at least one value")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, x.size, size=(n_resamples, x.size))
    means = x[idx].mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return float(x.mean()), float(lo), float(hi)


def paired_bootstrap_ci(
    a: Sequence[float], b: Sequence[float], **kw: float | int
) -> tuple[float, float, float]:
    """Bootstrap CI of mean(a - b) for paired per-CV values."""
    if len(a) != len(b):
        raise ValueError("paired samples must have equal length")
    diff = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    return bootstrap_ci(diff.tolist(), **kw)  # type: ignore[arg-type]


def paired_permutation_p(
    a: Sequence[float],
    b: Sequence[float],
    n_permutations: int = 10_000,
    seed: int = DEFAULT_SEED,
) -> float:
    """Two-sided sign-flip permutation test on paired differences (with +1 correction)."""
    if len(a) != len(b):
        raise ValueError("paired samples must have equal length")
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    if d.size == 0:
        raise ValueError("need at least one pair")
    observed = abs(d.mean())
    rng = np.random.default_rng(seed)
    signs = rng.choice((-1.0, 1.0), size=(n_permutations, d.size))
    perm = np.abs((signs * d).mean(axis=1))
    return float((np.sum(perm >= observed - 1e-12) + 1) / (n_permutations + 1))


def mcnemar_exact_p(b: int, c: int) -> float:
    """Exact two-sided McNemar p from discordant counts b (A right, B wrong) and c (A wrong, B right)."""
    if b < 0 or c < 0:
        raise ValueError("counts must be non-negative")
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(comb(n, i) for i in range(k + 1)) / 2**n
    return float(min(1.0, 2 * tail))


def mcnemar_from_pairs(correct_a: Sequence[bool], correct_b: Sequence[bool]) -> float:
    if len(correct_a) != len(correct_b):
        raise ValueError("paired samples must have equal length")
    b = sum(1 for x, y in zip(correct_a, correct_b, strict=True) if x and not y)
    c = sum(1 for x, y in zip(correct_a, correct_b, strict=True) if y and not x)
    return mcnemar_exact_p(b, c)


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm step-down adjusted p-values, returned in input order."""
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted
