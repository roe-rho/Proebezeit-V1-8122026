"""Pilot A hand calculation (docs/DECISION_LOG.md section 6)."""

from fractions import Fraction

from proebezeit.models.sim import Outcome
from proebezeit.sim.engine import run_board
from proebezeit.sim.scenarios import pilot_a


def test_pilot_a_matches_hand_calculation() -> None:
    res = run_board(pilot_a(), seed=0, record=True)
    m = res.metrics
    assert m.outcome == Outcome.DRAINED
    done_times = sorted(
        {
            c["id"]: c["lead"] for f in res.frames for c in f["cards"] if c["lead"] is not None
        }.values()
    )
    assert done_times == [5.0, 8.0, 11.0]
    assert m.makespan_h == 11.0
    assert m.freeze_h == 2.0  # card-hours
    assert Fraction(m.stage_s_up["b"]).limit_denominator(100) == Fraction(2, 11)
    assert m.d_cfd == 24.0  # from t = 0, backlog included (DECISION_LOG C12)
    assert m.lead_p50 == 8.0
    # cycle times from first pull: 5, 6, 6 -> sum 17
    assert abs(m.avg_wip * m.makespan_h - 17.0) < 1e-12
    assert m.littles_law_err < 1e-12 and m.dcfd_check_err < 1e-12
    assert abs(m.flow_eff - 15 / 24) < 1e-12


def test_pilot_a_worker_states() -> None:
    res = run_board(pilot_a(), seed=0)
    a, b = res.worker_times["S1"], res.worker_times["S2"]
    assert a["busy"] == 6.0 and a["held"] == 2.0 and a["no_work_left"] == 3.0
    assert b["busy"] == 9.0 and b["starved"] == 2.0
    assert sum(a.values()) == sum(b.values()) == 11.0
