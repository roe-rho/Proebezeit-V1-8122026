"""Rotation arms: where on a board does one sealed worker change the flow? (H5, H7)

For one industry board and one rule set the arms are
- ``baseline`` - synthetic seats only,
- one arm per stage - the CV worker replaces one synthetic seat of that stage (DECISION_LOG D14),
each with swarming off and on. Every arm runs the same seeds (CRN), so differences are paired.

The CV worker swarms only into downstream stages where its stage fit is ELIGIBLE (D5).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from proebezeit.models.sim import BoardConfig, WorkerSpec
from proebezeit.models.worker_input import RuleSet, StageStatus, WorkerInputV1

CV_SEAT_ID = "CV"
BASELINE = "baseline"


@dataclass(frozen=True)
class Arm:
    arm_id: str
    industry_id: str
    stage_id: str  # BASELINE for the baseline arm
    swarming: bool
    rule_set: RuleSet
    config: BoardConfig


def arm_id(industry_id: str, stage_id: str, swarming: bool, rule_set: str) -> str:
    return f"{industry_id}:{stage_id}:{'swarm' if swarming else 'noswarm'}:{rule_set}"


def cv_seat(
    worker: WorkerInputV1,
    board: BoardConfig,
    home: str,
    rule_set: RuleSet,
    kinds: Mapping[str, str] | None = None,
) -> WorkerSpec:
    """``kinds`` maps board stage ids to industry stage ids (board lab ids st_1..st_6)."""
    ids = board.stage_ids()
    kind = kinds or {s: s for s in ids}

    def fit(s: str) -> Any:
        return worker.fit(board.industry_id, kind[s], rule_set)

    factors = {s: fit(s).speed_factor_milli for s in ids}
    downstream = ids[ids.index(home) + 1 :]
    swarm_to = tuple(s for s in downstream if fit(s).status == StageStatus.ELIGIBLE)
    return WorkerSpec(
        worker_id=CV_SEAT_ID, home=home, is_cv=True, factors_milli=factors, swarm_to=swarm_to
    )


def place(board: BoardConfig, seat: WorkerSpec) -> BoardConfig:
    """Replace the last synthetic seat of ``seat.home`` with ``seat``."""
    seats = list(board.seats())
    for i in range(len(seats) - 1, -1, -1):
        if seats[i].home == seat.home and not seats[i].is_cv:
            seats[i] = seat
            return BoardConfig.model_validate({**board.model_dump(), "workers": seats})
    raise ValueError(f"stage {seat.home!r} has no synthetic seat to replace")


def rotation_arms(board: BoardConfig, worker: WorkerInputV1, rule_set: RuleSet) -> list[Arm]:
    arms: list[Arm] = []
    for swarming in (False, True):
        base = board.model_copy(update={"swarming": swarming})
        arms.append(
            Arm(
                arm_id(board.industry_id, BASELINE, swarming, rule_set),
                board.industry_id,
                BASELINE,
                swarming,
                rule_set,
                base,
            )
        )
        for sid in board.stage_ids():
            cfg = place(base, cv_seat(worker, board, sid, rule_set))
            arms.append(
                Arm(
                    arm_id(board.industry_id, sid, swarming, rule_set),
                    board.industry_id,
                    sid,
                    swarming,
                    rule_set,
                    cfg,
                )
            )
    return arms
