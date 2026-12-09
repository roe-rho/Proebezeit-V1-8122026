"""Monte Carlo forecasts from a run's own throughput so far (board lab "Forecasting" view).

The two classic Kanban forecasts:

- **When**: how many hours until ``items`` more cards are done?
- **How many**: how many cards will be done in the next ``blocks`` time blocks?

History = cards finished per complete block of ``block_h`` hours in ``[0, now)``. One trial draws
blocks from that history with replacement (all blocks equally likely). With ``n`` sorted trial
results ``x_(1) <= ... <= x_(n)`` and a likelihood ``q``:

- When: the smallest ``h`` with at least ``q`` of the trials done within ``h`` hours,
  ``x_(ceil(n*q))`` (more likely = later).
- How many: the largest ``v`` with at least ``q`` of the trials delivering ``v`` or more,
  ``x_(floor(n*(1-q)) + 1)`` (more likely = fewer cards).

All randomness comes from ``SeedSequence([seed, FORECAST_STREAM, frame])``: the same run and the
same frame always give the same forecast. This describes the spread of the simulated run's own
throughput; it is not a prediction about real people.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

FORECAST_STREAM = 9_001  # separate stream so forecasts never touch the simulation's draws
LIKELIHOODS = (50, 70, 85, 95)
TRIALS = 10_000
MIN_BLOCKS = 3  # fewer complete blocks of history: no forecast
MAX_BLOCKS = 2_000  # a "When" trial that needs more blocks than this counts as "not reached"


@dataclass(frozen=True)
class Forecast:
    mode: str  # "when" | "how_many"
    ok: bool
    reason: str = ""
    history: tuple[int, ...] = ()  # cards finished per complete block, oldest first
    block_h: float = 0.0
    trials: int = 0
    values: dict[int, float] = field(default_factory=dict)  # likelihood % -> hours or cards
    histogram: tuple[tuple[float, int], ...] = ()  # (result, number of trials), sorted
    not_reached: int = 0  # When: trials that did not finish within MAX_BLOCKS


def history_blocks(done_times: list[float], now: float, block_h: float) -> list[int]:
    """Cards finished in each complete block [k*b, (k+1)*b) that ends at or before ``now``."""
    if block_h <= 0:
        raise ValueError("block_h must be > 0")
    n = math.floor(now / block_h + 1e-9)
    counts = [0] * n
    for t in done_times:
        k = math.floor(t / block_h)
        if 0 <= k < n:
            counts[k] += 1
    return counts


def _rng(seed: int, frame: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([seed, FORECAST_STREAM, frame]))


def _hist(x: np.ndarray) -> tuple[tuple[float, int], ...]:
    vals, counts = np.unique(x, return_counts=True)
    return tuple((float(v), int(c)) for v, c in zip(vals, counts, strict=True))


def _check(history: list[int], block_h: float, mode: str) -> Forecast | None:
    if len(history) < MIN_BLOCKS:
        return Forecast(mode, False, f"needs at least {MIN_BLOCKS} complete blocks of {block_h:g} h "
                        f"of history (has {len(history)})", tuple(history), block_h)  # fmt: skip
    if sum(history) == 0:
        return Forecast(mode, False, "no card finished yet, so there is no throughput to sample",
                        tuple(history), block_h)  # fmt: skip
    return None


def when(history: list[int], block_h: float, items: int, seed: int, frame: int,
         trials: int = TRIALS) -> Forecast:  # fmt: skip
    if items < 1:
        raise ValueError("items must be >= 1")
    bad = _check(history, block_h, "when")
    if bad:
        return bad
    rng = _rng(seed, frame)
    h = np.asarray(history, dtype=np.int64)
    blocks = np.full(trials, -1, dtype=np.int64)
    total = np.zeros(trials, dtype=np.int64)
    used = 0
    chunk = max(8, math.ceil(items / max(h.mean(), 1e-9)) * 2)
    while used < MAX_BLOCKS and (blocks < 0).any():
        k = min(chunk, MAX_BLOCKS - used)
        draws = h[rng.integers(0, h.size, size=(trials, k))]
        cum = total[:, None] + np.cumsum(draws, axis=1)
        hit = cum >= items
        first = np.where(hit.any(axis=1), hit.argmax(axis=1), -1)
        new = (blocks < 0) & (first >= 0)
        blocks[new] = used + first[new] + 1
        total = cum[:, -1]
        used += k
    reached = blocks[blocks > 0].astype(float) * block_h
    not_reached = int((blocks < 0).sum())
    if reached.size == 0:
        return Forecast("when", False, "the throughput so far never reaches that many cards",
                        tuple(history), block_h, trials, not_reached=not_reached)  # fmt: skip
    x = np.sort(np.concatenate([reached, np.full(not_reached, np.inf)]))
    values = {q: float(x[-(-trials * q // 100) - 1]) for q in LIKELIHOODS}  # x_(ceil(n*q))
    return Forecast("when", True, "", tuple(history), block_h, trials, values, _hist(reached),
                    not_reached)  # fmt: skip


def how_many(history: list[int], block_h: float, blocks: int, seed: int, frame: int,
             trials: int = TRIALS) -> Forecast:  # fmt: skip
    if blocks < 1:
        raise ValueError("blocks must be >= 1")
    bad = _check(history, block_h, "how_many")
    if bad:
        return bad
    rng = _rng(seed, frame)
    h = np.asarray(history, dtype=np.int64)
    x = np.sort(h[rng.integers(0, h.size, size=(trials, blocks))].sum(axis=1))
    values = {q: float(x[trials * (100 - q) // 100]) for q in LIKELIHOODS}  # x_(floor(n*(1-q))+1)
    return Forecast("how_many", True, "", tuple(history), block_h, trials, values, _hist(x))
