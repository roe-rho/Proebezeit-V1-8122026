"""Rework, deadlock, outcomes, blocking, swarming, Little's Law, CRN pairing (Pilot B)."""

import math

import numpy as np
import pytest

from proebezeit.models.sim import BoardConfig, Outcome, WorkerSpec
from proebezeit.sim.crn import Draws
from proebezeit.sim.engine import run_board
from proebezeit.sim.scenarios import SCENARIOS, industry_board, pilot_a


def _with(cfg: BoardConfig, **kw: object) -> BoardConfig:
    return cfg.model_copy(update=kw)


def test_deadlock_detected() -> None:
    """An unstaffed stage: card 1 waits in b forever, card 2 is frozen in a behind it."""
    base = pilot_a()
    stages = (base.stages[0], base.stages[1].model_copy(update={"workers": 0}))
    m = run_board(_with(base, stages=stages), seed=0).metrics
    assert m.outcome == Outcome.DEADLOCKED
    assert m.makespan_h == 4.0 and m.cards_done == 0
    assert math.isnan(m.littles_law_err)


def test_capped_outcomes() -> None:
    assert (
        run_board(_with(pilot_a(), horizon_h=4.0), seed=0).metrics.outcome == Outcome.CAPPED_HORIZON
    )
    assert (
        run_board(_with(pilot_a(), event_guard=2), seed=0).metrics.outcome == Outcome.CAPPED_EVENTS
    )


@pytest.mark.parametrize("industry", ["software", "manufacturing", "education"])
def test_littles_law_every_run(industry: str) -> None:
    for seed in range(20):
        m = run_board(industry_board(industry), seed=seed).metrics
        if m.outcome == Outcome.DRAINED:
            assert m.littles_law_err < 1e-9
            assert m.dcfd_check_err < 1e-9
            assert 0 < m.flow_eff <= 1


def test_software_rework_happens_and_is_capped() -> None:
    total = sum(
        run_board(industry_board("software"), seed=s).metrics.rework_count for s in range(20)
    )
    assert total > 0
    sc = SCENARIOS["software"].model_copy(update={"rework_p": 1.0, "rework_max": 2})
    m = run_board(_with(industry_board("software", cards=10), scenario=sc), seed=1).metrics
    assert m.outcome == Outcome.DRAINED
    assert m.rework_count == 2 * 10  # every card returns exactly rework_max times


def test_blocking_releases_or_holds_worker() -> None:
    sc = SCENARIOS["education"].model_copy(update={"block_p": 1.0})
    cfg = _with(industry_board("education"), scenario=sc)
    free = run_board(cfg, seed=3)
    held = run_board(_with(cfg, block_holds_worker=True), seed=3)
    assert free.metrics.block_h > 0 and held.metrics.block_h > 0
    assert held.metrics.makespan_h >= free.metrics.makespan_h
    assert sum(w["held"] for w in held.worker_times.values()) > sum(
        w["held"] for w in free.worker_times.values()
    )


def _cv_board(swarming: bool) -> BoardConfig:
    cfg = industry_board("software", swarming=swarming)
    seats = (
        WorkerSpec(
            worker_id="CV",
            home="sw_development",
            is_cv=True,
            factors_milli={"sw_development": 900, "sw_testing_review": 850},
            swarm_to=("sw_testing_review",),
        ),
        WorkerSpec(worker_id="S1", home="sw_development"),
        WorkerSpec(worker_id="S2", home="sw_testing_review"),
        WorkerSpec(worker_id="S3", home="sw_testing_review"),
    )
    return _with(cfg, workers=seats)


def test_swarming_only_cv_and_downstream() -> None:
    total_on = 0.0
    for seed in range(10):
        on = run_board(_cv_board(True), seed=seed)
        off = run_board(_cv_board(False), seed=seed)
        total_on += on.worker_times["CV"]["swarming"]
        assert off.worker_times["CV"]["swarming"] == 0
        for wid in ("S1", "S2", "S3"):
            assert on.worker_times[wid]["swarming"] == 0
    assert total_on > 0


def test_rework_return_may_exceed_wip_and_never_deadlocks_default_boards() -> None:
    """G15: returns are sent back regardless of the upstream WIP limit."""
    for seed in range(50):
        assert run_board(industry_board("software"), seed=seed).metrics.outcome == Outcome.DRAINED


def test_baseline_swarming_toggle_is_identical() -> None:
    """Synthetic workers never swarm (DECISION_LOG C6) -> on/off baseline arms are identical."""
    for seed in range(10):
        a = run_board(industry_board("software", swarming=True), seed=seed).metrics
        b = run_board(industry_board("software", swarming=False), seed=seed).metrics
        assert a == b


def test_pilot_b_crn_pairing() -> None:
    """100 seed pairs, swarming on/off: identical draws per [card, stage, attempt]."""
    for seed in range(100):
        on = run_board(_cv_board(True), seed=seed)
        off = run_board(_cv_board(False), seed=seed)
        common = on.used_draws.keys() & off.used_draws.keys()
        assert common
        assert all(on.used_draws[k] == off.used_draws[k] for k in common)


def test_draws_depend_only_on_seed_and_shape() -> None:
    a, b = Draws.make(7, 30, 2, 4), Draws.make(7, 30, 2, 4)
    assert np.array_equal(a.normal, b.normal) and np.array_equal(a.rework_u, b.rework_u)
    assert not np.array_equal(a.normal, Draws.make(8, 30, 2, 4).normal)
    with pytest.raises(ValueError):
        Draws.make(1, 0, 2, 1)


def test_same_seed_same_result() -> None:
    cfg = industry_board("education")
    assert run_board(cfg, seed=11).metrics == run_board(cfg, seed=11).metrics


def test_config_validation() -> None:
    with pytest.raises(ValueError):
        _ = industry_board("software", ["sw_nonexistent"])
    with pytest.raises(ValueError):
        BoardConfig.model_validate(
            {
                **pilot_a().model_dump(),
                "workers": [{"worker_id": "X", "home": "b", "swarm_to": ["a"]}],
            }
        )
