"""Engine validation against queueing theory (docs/06 P2): M/M/1, Jackson tandem, MVA closed line."""

import numpy as np
import pytest

from proebezeit.models.sim import BoardConfig, Outcome, ScenarioConfig, StageConfig
from proebezeit.sim.engine import run_board

BIG = 10_000


def _board(
    scales: tuple[float, ...], *, arrival: float | None, conwip: int | None, cards: int
) -> BoardConfig:
    return BoardConfig(
        stages=tuple(
            StageConfig(stage_id=f"s{i}", label=f"S{i}", wip_limit=BIG, workers=1)
            for i in range(len(scales))
        ),
        scenario=ScenarioConfig(
            service_dist="exponential",
            size_hours={"M": 1.0},
            size_mix={"M": 1.0},
            stage_scale=scales,
        ),
        cards=cards,
        horizon_h=1e12,
        event_guard=10**9,
        arrival_rate=arrival,
        conwip_limit=conwip,
    )


def _mean_sojourn(cfg: BoardConfig, seeds: range) -> float:
    vals = []
    for s in seeds:
        m = run_board(cfg, seed=s).metrics
        assert m.outcome == Outcome.DRAINED
        vals.append(m.d_cfd / m.cards_done)  # drained: D_CFD = sum of lead times
    return float(np.mean(vals))


@pytest.mark.slow
def test_mm1_mean_sojourn() -> None:
    lam, mu = 0.5, 1.0
    w = _mean_sojourn(_board((1.0,), arrival=lam, conwip=None, cards=20_000), range(3))
    assert w == pytest.approx(1 / (mu - lam), rel=0.05)


@pytest.mark.slow
def test_jackson_tandem_mean_sojourn() -> None:
    lam, mu1, mu2 = 0.5, 1.0, 1.25
    w = _mean_sojourn(_board((1.0, 1 / mu2), arrival=lam, conwip=None, cards=20_000), range(3))
    assert w == pytest.approx(1 / (mu1 - lam) + 1 / (mu2 - lam), rel=0.05)


def mva_throughput(service: list[float], n: int) -> float:
    q = [0.0] * len(service)
    x = 0.0
    for k in range(1, n + 1):
        r = [s * (1 + qi) for s, qi in zip(service, q, strict=True)]
        x = k / sum(r)
        q = [x * ri for ri in r]
    return x


def test_mva_reference_values() -> None:
    assert mva_throughput([1.0], 1) == pytest.approx(1.0)
    assert mva_throughput([1.0, 1.0], 2) == pytest.approx(2 / 3)


@pytest.mark.slow
def test_conwip_line_matches_mva() -> None:
    service = [1.0, 1 / 1.5]
    n = 3
    xs = []
    for s in range(3):
        m = run_board(_board(tuple(service), arrival=None, conwip=n, cards=20_000), seed=s).metrics
        xs.append(m.throughput_per_h)
    assert float(np.mean(xs)) == pytest.approx(mva_throughput(service, n), rel=0.03)
