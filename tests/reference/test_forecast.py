"""Monte Carlo forecasts: hand-checkable cases, the likelihood rules, determinism, edge cases."""

from __future__ import annotations

import math
from fractions import Fraction
from itertools import product

import numpy as np
import pytest

from proebezeit.sim import forecast as fc
from proebezeit.sim.engine import run_board
from proebezeit.sim.scenarios import industry_board


def test_history_counts_only_complete_blocks() -> None:
    # blocks of 8 h: [0,8) has 2, [8,16) has 0, [16,24) has 1; t = 27 is in the open block
    assert fc.history_blocks([1.0, 7.9, 16.0, 27.0], now=27.5, block_h=8.0) == [2, 0, 1]
    assert fc.history_blocks([], now=5.0, block_h=8.0) == []
    assert fc.history_blocks([8.0], now=16.0, block_h=8.0) == [0, 1]  # 8.0 starts block 2


def test_constant_throughput_is_exact() -> None:
    # every block delivers exactly 2 cards -> no spread at all
    w = fc.when([2, 2, 2, 2], 8.0, items=5, seed=1, frame=0, trials=1000)
    assert w.ok and set(w.values.values()) == {24.0}  # 3 blocks needed for 5 cards
    m = fc.how_many([2, 2, 2], 8.0, blocks=4, seed=1, frame=0, trials=1000)
    assert m.ok and set(m.values.values()) == {8.0}


def test_likelihood_rules_match_the_definitions() -> None:
    hist = [0, 1, 3, 2, 1]
    n = 4000
    m = fc.how_many(hist, 8.0, blocks=3, seed=7, frame=4, trials=n)
    rng = np.random.default_rng(np.random.SeedSequence([7, fc.FORECAST_STREAM, 4]))
    x = np.sort(np.asarray(hist)[rng.integers(0, len(hist), size=(n, 3))].sum(axis=1))
    for q in fc.LIKELIHOODS:
        v = m.values[q]
        assert (x >= v).mean() >= q / 100  # at least q % deliver v or more ...
        assert (x >= v + 1).mean() < q / 100  # ... and v is the largest such value
    w = fc.when(hist, 8.0, items=6, seed=7, frame=4, trials=n)
    assert w.ok
    values = [w.values[q] for q in fc.LIKELIHOODS]
    assert values == sorted(values)  # more likely = later (When)
    hm = [m.values[q] for q in fc.LIKELIHOODS]
    assert hm == sorted(hm, reverse=True)  # more likely = fewer cards (How many)
    assert sum(c for _, c in w.histogram) + w.not_reached == n


def test_monte_carlo_matches_exact_enumeration() -> None:
    # history 1, 2, 0 cards per block: every outcome is listed exactly (ronancalculations/ guide)
    hist = [1, 2, 0]
    pairs = [a + b for a, b in product(hist, repeat=2)]

    def at_least(v: int) -> Fraction:
        return Fraction(sum(x >= v for x in pairs), len(pairs))

    def within(k: int) -> Fraction:
        seqs = list(product(hist, repeat=k))
        return Fraction(sum(sum(c) >= 3 for c in seqs), len(seqs))

    hm = fc.how_many(hist, 8.0, blocks=2, seed=1, frame=0, trials=100_000).values
    wh = fc.when(hist, 8.0, items=3, seed=1, frame=0, trials=100_000).values
    for q in fc.LIKELIHOODS:
        share = Fraction(q, 100)
        assert hm[q] == max(v for v in range(5) if at_least(v) >= share)
        assert wh[q] == 8.0 * min(k for k in range(1, 12) if within(k) >= share)
    assert hm == {50: 2.0, 70: 1.0, 85: 1.0, 95: 0.0}
    assert wh == {50: 24.0, 70: 32.0, 85: 40.0, 95: 48.0}


def test_same_inputs_same_forecast() -> None:
    a = fc.when([1, 0, 2, 1], 8.0, items=4, seed=3, frame=10)
    b = fc.when([1, 0, 2, 1], 8.0, items=4, seed=3, frame=10)
    assert a == b


def test_not_enough_history() -> None:
    assert not fc.when([3, 1], 8.0, items=2, seed=0, frame=0).ok
    f = fc.how_many([0, 0, 0], 8.0, blocks=2, seed=0, frame=0)
    assert not f.ok and "no card finished" in f.reason
    with pytest.raises(ValueError):
        fc.when([1, 1, 1], 8.0, items=0, seed=0, frame=0)


def test_rare_throughput_can_stay_unreached() -> None:
    # 1 card in 50 blocks: some trials need more than MAX_BLOCKS blocks for 60 cards
    f = fc.when([1] + [0] * 49, 8.0, items=60, seed=0, frame=0, trials=200)
    assert f.ok and f.not_reached > 0 and math.isinf(f.values[95])


def test_start_frame_has_every_card_in_the_backlog() -> None:
    r = run_board(industry_board("software"), seed=20261111, record=True)
    first = r.frames[0]
    assert first["t"] == 0.0
    assert {c["col"] for c in first["cards"]} == {"backlog"} and len(first["cards"]) == 30
    assert any(c["col"] != "backlog" for c in r.frames[1]["cards"])
