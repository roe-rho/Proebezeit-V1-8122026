"""P3: arm counts, CRN pairing, off-v1 null control, flat streaming CSV, verdict rules."""

import csv
import io

import numpy as np
import pytest

from proebezeit.data.stage_fit import all_stage_fits, stage_fit
from proebezeit.experiments.aggregate import paired_rel_ci, verdict
from proebezeit.experiments.csv_sink import header, safe_cell
from proebezeit.experiments.profiles import demo_worker
from proebezeit.experiments.rotation import BASELINE, cv_seat, place, rotation_arms
from proebezeit.experiments.runner import run_rotation
from proebezeit.experiments.sensitivity import null_control_ok
from proebezeit.models.worker_input import StageStatus
from proebezeit.sim.scenarios import industry_board

DEV = {"sw_development": 72, "sw_testing_review": 1}


def test_stage_fit_rules() -> None:
    assert stage_fit("software", "sw_development", 72, "mild-v1").speed_factor_milli == 850
    assert stage_fit("software", "sw_development", 3, "steep-v1").speed_factor_milli == 1350
    f = stage_fit("software", "sw_development", 2, "mild-v1")
    assert (f.status, f.speed_factor_milli, f.novice) == (StageStatus.INELIGIBLE, 1250, True)
    u = stage_fit("software", "sw_development", 0, "off-v1")
    assert (u.status, u.speed_factor_milli) == (StageStatus.UNKNOWN, 1000)
    fits = all_stage_fits({})
    assert len(fits) == 18 * 3
    with pytest.raises(KeyError):
        all_stage_fits({"nope": 1})


def test_arm_count_and_seat_replacement() -> None:
    board = industry_board("software")
    arms = rotation_arms(board, demo_worker(DEV), "mild-v1")
    assert len(arms) == 2 * (1 + len(board.stages)) == 6
    assert len({a.arm_id for a in arms}) == 6
    for a in arms:
        seats = a.config.seats()
        assert len(seats) == len(board.seats())
        cv = [s for s in seats if s.is_cv]
        assert len(cv) == (0 if a.stage_id == BASELINE else 1)


def test_cv_swarms_only_into_eligible_downstream() -> None:
    board = industry_board("software")
    w = demo_worker(DEV)
    assert cv_seat(w, board, "sw_development", "mild-v1").swarm_to == ()  # testing: 1 month
    w2 = demo_worker({"sw_development": 72, "sw_testing_review": 12})
    assert cv_seat(w2, board, "sw_development", "mild-v1").swarm_to == ("sw_testing_review",)
    assert cv_seat(w2, board, "sw_testing_review", "mild-v1").swarm_to == ()


def test_place_rejects_unstaffed_stage() -> None:
    board = industry_board("software")
    stages = (board.stages[0], board.stages[1].model_copy(update={"workers": 0}))
    with pytest.raises(ValueError):
        place(
            board.model_copy(update={"stages": stages}),
            cv_seat(demo_worker(DEV), board, "sw_testing_review", "mild-v1"),
        )


def test_off_v1_null_control_is_exactly_baseline() -> None:
    res = run_rotation(
        "exp", industry_board("software"), demo_worker(DEV), "off-v1", 40, n_boot=200
    )
    for r in res.results:
        assert null_control_ok(r)
        for c in r.comparisons.values():
            if not np.isnan(c.rel):
                assert c.rel == 0.0


def test_mild_dev_expert_changes_flow_and_csv_is_flat() -> None:
    buf = io.StringIO()
    res = run_rotation(
        "exp",
        industry_board("software"),
        demo_worker(DEV),
        "mild-v1",
        60,
        csv_stream=buf,
        n_boot=200,
    )
    rows = list(csv.reader(io.StringIO(buf.getvalue())))
    assert rows[0] == header(industry_board("software").stage_ids())
    assert len(rows) == 1 + 6 * 60
    assert all(len(r) == len(rows[0]) for r in rows)
    dev = next(r for r in res.results if r.arm_id == "software:sw_development:noswarm:mild-v1")
    assert (
        dev.n_pairs > 0 and dev.comparisons["d_cfd"].arm_mean != dev.comparisons["d_cfd"].base_mean
    )
    assert res.bottleneck in industry_board("software").stage_ids()


def test_pool_gives_identical_results() -> None:
    a = run_rotation(
        "e", industry_board("manufacturing"), demo_worker(DEV), "mild-v1", 10, n_boot=50
    )
    b = run_rotation(
        "e",
        industry_board("manufacturing"),
        demo_worker(DEV),
        "mild-v1",
        10,
        n_boot=50,
        processes=2,
    )
    assert a.results == b.results


def test_verdicts() -> None:
    assert verdict(0.06, 0.10, 0.05, True) == "better"
    assert verdict(-0.10, -0.06, 0.05, False) == "better"
    assert verdict(-0.10, -0.06, 0.05, True) == "worse"
    assert verdict(-0.04, 0.04, 0.05, True) == "negligible"
    assert verdict(-0.01, 0.08, 0.05, True) == "inconclusive"
    assert verdict(float("nan"), float("nan"), 0.05, True) == "undefined"


def test_paired_rel_ci_zero_base_and_seed_fixed() -> None:
    assert np.isnan(paired_rel_ci(np.zeros(5), np.ones(5))[0])
    x = np.arange(1.0, 51.0)
    assert paired_rel_ci(x, x * 1.1, n_boot=300) == paired_rel_ci(x, x * 1.1, n_boot=300)
    rel, lo, hi = paired_rel_ci(x, x * 1.1, n_boot=300)
    assert abs(rel - 0.1) < 1e-12 and lo <= rel <= hi


def test_csv_injection_guard() -> None:
    assert safe_cell("=1+1") == "'=1+1"
    assert safe_cell("@x") == "'@x"
    assert safe_cell(-1.5) == "-1.5"
    assert safe_cell(True) == "true"
    assert safe_cell(0.1) == "0.1"
