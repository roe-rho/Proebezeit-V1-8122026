"""Sensitivity over the experience rule sets (DECISION_LOG D2-D4, docs/07 section 2).

- ``off-v1`` is the null control: the CV worker works at the speed of a synthetic seat, so every
  arm with swarming OFF must come out ``negligible`` (or ``undefined``) against its baseline. Swarming
  arms may still differ under off-v1, because swarming itself (not speed) changes the flow.
- A finding is ``robust`` when ``mild-v1`` and ``steep-v1`` give the same verdict, otherwise
  ``assumption-dependent``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from proebezeit.experiments.aggregate import ArmResult

Robustness = Literal["robust", "assumption-dependent"]


def null_control_ok(off: ArmResult) -> bool:
    return all(c.verdict in ("negligible", "undefined") for c in off.comparisons.values())


def robustness(by_rule: Mapping[str, ArmResult], measure: str) -> Robustness:
    mild = by_rule["mild-v1"].comparisons.get(measure)
    steep = by_rule["steep-v1"].comparisons.get(measure)
    if mild is None or steep is None:
        return "assumption-dependent"
    return "robust" if mild.verdict == steep.verdict else "assumption-dependent"
