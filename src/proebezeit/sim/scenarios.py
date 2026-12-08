"""Industry presets (DECISION_LOG D11, D13, D14) and the locked Pilot A board.

Timings are documented placeholders until calibrated (Jira data for Software, Bosch data for
Manufacturing); Education has no public timing data and is covered by sensitivity runs.
"""

from __future__ import annotations

from proebezeit.data import tables
from proebezeit.models.sim import BoardConfig, ScenarioConfig, StageConfig

MIX = {"S": 0.4, "M": 0.4, "L": 0.2}

SCENARIOS: dict[str, ScenarioConfig] = {
    "manufacturing": ScenarioConfig(
        service_dist="deterministic", size_hours={"S": 1.0, "M": 2.0, "L": 4.0}, size_mix=MIX
    ),
    "software": ScenarioConfig(
        service_dist="lognormal",
        size_hours={"S": 2.0, "M": 4.0, "L": 8.0},
        size_mix=MIX,
        sigma=0.6,
        rework_from="sw_testing_review",
        rework_to="sw_development",
        rework_p=0.20,
        rework_max=3,
    ),
    "education": ScenarioConfig(
        service_dist="exponential",
        size_hours={"S": 1.5, "M": 3.0, "L": 6.0},
        size_mix=MIX,
        block_p=0.15,
        block_mean_h=4.0,
    ),
}

DEFAULT_WORKERS = 2
DEFAULT_WIP = 3


def industry_board(
    industry_id: str,
    stage_ids: list[str] | None = None,
    *,
    wip: int = DEFAULT_WIP,
    workers: int = DEFAULT_WORKERS,
    swarming: bool = False,
    cards: int = 30,
) -> BoardConfig:
    """Board for an industry; default = its 2 default stages (= the 4-column preset)."""
    rows = tables.stages(industry_id)
    if stage_ids is None:
        chosen = [r for r in rows if r.is_default]
    else:
        by_id = {r.stage_id: r for r in rows}
        unknown = [s for s in stage_ids if s not in by_id]
        if unknown:
            raise ValueError(f"unknown stages for {industry_id}: {unknown}")
        chosen = sorted((by_id[s] for s in stage_ids), key=lambda r: r.position)
    stages = tuple(
        StageConfig(
            stage_id=r.stage_id, label=r.label_en, wip_limit=wip, workers=workers, pen=r.pen
        )
        for r in chosen
    )
    return BoardConfig(
        industry_id=industry_id,
        stages=stages,
        scenario=SCENARIOS[industry_id],
        cards=cards,
        swarming=swarming,
    )


def pilot_a() -> BoardConfig:
    """Locked benchmark: Backlog + A (2 h) + B (3 h) + Done, WIP 1, 1 worker each, 3 cards."""
    return BoardConfig(
        industry_id="pilot_a",
        stages=(
            StageConfig(stage_id="a", label="Stage A", wip_limit=1, workers=1),
            StageConfig(stage_id="b", label="Stage B", wip_limit=1, workers=1),
        ),
        scenario=ScenarioConfig(
            service_dist="deterministic",
            size_hours={"M": 1.0},
            size_mix={"M": 1.0},
            stage_scale=(2.0, 3.0),
        ),
        cards=3,
    )
