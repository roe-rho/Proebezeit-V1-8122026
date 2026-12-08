"""Stage months -> StageFit for every stage of every industry under every rule set.

DECISION_LOG D3-D5: ELIGIBLE needs >= 3 stage months and gets the band factor; INELIGIBLE
(0 < months < 3) and UNKNOWN (no evidence) get the novice factor of the rule set.
"""

from __future__ import annotations

from collections.abc import Mapping

from proebezeit.data import tables
from proebezeit.models.worker_input import RuleSet, StageFit, StageStatus

RULE_SETS: tuple[RuleSet, ...] = ("off-v1", "mild-v1", "steep-v1")


def stage_fit(industry_id: str, stage_id: str, months: int, rule_set: RuleSet) -> StageFit:
    if months < 0:
        raise ValueError("months must be >= 0")
    novice_milli, eligible_min = tables.rule_constants(rule_set)
    if months >= eligible_min:
        status, factor, novice = (
            StageStatus.ELIGIBLE,
            tables.factor_for_months(months, rule_set),
            False,
        )
    elif months > 0:
        status, factor, novice = StageStatus.INELIGIBLE, novice_milli, True
    else:
        status, factor, novice = StageStatus.UNKNOWN, novice_milli, True
    return StageFit(
        industry_id=industry_id,
        stage_id=stage_id,
        stage_months=months,
        status=status,
        speed_factor_milli=factor,
        rule_set=rule_set,
        novice=novice,
    )


def all_stage_fits(stage_months: Mapping[str, int]) -> tuple[StageFit, ...]:
    """``stage_months`` maps stage_id -> months; missing stages count as 0 (UNKNOWN)."""
    known = {s.stage_id for ind in tables.industries() for s in tables.stages(ind)}
    unknown = set(stage_months) - known
    if unknown:
        raise KeyError(f"unknown stage ids: {sorted(unknown)}")
    out: list[StageFit] = []
    for ind in tables.industries():
        for s in tables.stages(ind):
            for rs in RULE_SETS:
                out.append(stage_fit(ind, s.stage_id, stage_months.get(s.stage_id, 0), rs))
    return tuple(out)
