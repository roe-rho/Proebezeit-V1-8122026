"""Common random numbers: every draw is pre-generated and indexed [card, stage, attempt].

Each stream has its own ``SeedSequence([seed, stream])`` so the arrays depend only on the seed and
the board shape, never on the order in which a policy (e.g. swarming) consumes them.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

(
    STREAM_SIZE,
    STREAM_NORMAL,
    STREAM_EXP,
    STREAM_REWORK,
    STREAM_BLOCK_U,
    STREAM_BLOCK_E,
    STREAM_ARR,
) = range(7)

F64 = NDArray[np.float64]


def _rng(seed: int, stream: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([seed, stream]))


@dataclass(frozen=True)
class Draws:
    seed: int
    size_u: F64  # (cards,)
    normal: F64  # (cards, stages, attempts)
    expo: F64  # (cards, stages, attempts)
    rework_u: F64  # (cards, stages, attempts)
    block_u: F64  # (cards, stages, attempts)
    block_e: F64  # (cards, stages, attempts)
    arrival_e: F64  # (cards,)

    @classmethod
    def make(cls, seed: int, cards: int, stages: int, attempts: int) -> Draws:
        if cards < 1 or stages < 1 or attempts < 1:
            raise ValueError("draw shape must be positive")
        shape = (cards, stages, attempts)
        return cls(
            seed=seed,
            size_u=_rng(seed, STREAM_SIZE).random(cards),
            normal=_rng(seed, STREAM_NORMAL).standard_normal(shape),
            expo=_rng(seed, STREAM_EXP).standard_exponential(shape),
            rework_u=_rng(seed, STREAM_REWORK).random(shape),
            block_u=_rng(seed, STREAM_BLOCK_U).random(shape),
            block_e=_rng(seed, STREAM_BLOCK_E).standard_exponential(shape),
            arrival_e=_rng(seed, STREAM_ARR).standard_exponential(cards),
        )

    @property
    def attempts(self) -> int:
        return int(self.normal.shape[2])
