"""Board lab presets: industries, stages, limits and display-only card titles."""

from __future__ import annotations

from typing import Any

from proebezeit.data import tables
from proebezeit.data.stage_fit import RULE_SETS
from proebezeit.sim.scenarios import DEFAULT_WIP, DEFAULT_WORKERS, SCENARIOS

# Display only: the engine knows cards by number and size. Titles repeat in order.
TITLES: dict[str, tuple[str, ...]] = {
    "software": (
        "Add booking-flow regression tests",
        "Update an API dependency",
        "Migrate the legacy user data store",
        "Fix date parsing in invoices",
        "Patch a production API regression",
        "Rotate service credentials",
        "Add export to the reports page",
        "Speed up the search index build",
        "Remove an unused feature flag",
        "Document the payments webhook",
        "Fix timezone bug in reminders",
        "Split the settings page",
    ),
    "manufacturing": (
        "Bracket batch 40 pcs",
        "Housing assembly, lot A",
        "Gearbox cover rework",
        "Pump seal kit",
        "Control panel wiring",
        "Frame weld, lot B",
        "Sensor mount batch",
        "Motor flange 20 pcs",
        "Valve body inspection lot",
        "Cable harness set",
        "Bearing block batch",
        "Spare parts kit",
    ),
    "education": (
        "Fractions unit, grade 6",
        "Lab safety session",
        "Essay feedback round",
        "Field trip planning",
        "Reading group materials",
        "Mid-term practice set",
        "Parent evening slides",
        "Coding club worksheet",
        "History source pack",
        "Exam room setup",
        "Language oral practice",
        "Project week schedule",
    ),
}


LIMITS: dict[str, list[int]] = {
    "stages": [2, 6], "wip": [1, 6], "seats": [1, 4], "cards": [1, 200], "months": [0, 600],
    "rework_pct": [0, 50],
}  # fmt: skip


def default_rework_pct(industry_id: str, stage_id: str) -> int:
    sc = SCENARIOS[industry_id]
    return round(sc.rework_p * 100) if sc.rework_from == stage_id else 0


def board_presets(industry_id: str) -> list[dict[str, Any]]:
    """Starting topologies for the stage editor (DECISION_LOG B16). Stages are industry stage ids
    ("kinds"); names are display only."""
    rows = sorted(tables.stages(industry_id), key=lambda r: r.position)
    base = [r.stage_id for r in rows if r.is_default]
    first5 = [r.stage_id for r in rows[:5]]
    if industry_id == "software":
        first5 = ["sw_refinement", "sw_development", "sw_testing_review", "sw_operations",
                  "sw_support"]  # fmt: skip
    pens = {r.stage_id: r.pen for r in rows}
    label = {r.stage_id: r.label_en for r in rows}
    tight = next((s for s in base if pens[s] == "qa"), base[-1])

    def st(kind: str, wip: int = DEFAULT_WIP, seats: int = DEFAULT_WORKERS) -> dict[str, Any]:
        return {"kind": kind, "wip": wip, "seats": seats,
                "rework_pct": default_rework_pct(industry_id, kind)}  # fmt: skip

    three = [r.stage_id for r in rows[:3]]
    return [
        {"id": "baseline", "label": "2-stage baseline",
         "note": f"{' → '.join(label[s] for s in base)}, WIP 3, 2 seats each",
         "stages": [st(s) for s in base]},
        {"id": "full", "label": f"5-stage {industry_id}",
         "note": " → ".join(label[s] for s in first5), "stages": [st(s) for s in first5]},
        {"id": "bottleneck",
         "label": "QA bottleneck" if pens[tight] == "qa" else f"{label[tight]} bottleneck",
         "note": f"baseline with {label[tight]} WIP 2",
         "stages": [st(s, wip=2) if s == tight else st(s) for s in base]},
        {"id": "upstream", "label": "Upstream-heavy",
         "note": f"{' → '.join(label[s] for s in three)}, seats 3 / 3 / 1",
         "stages": [st(three[0], 4, 3), st(three[1], 4, 3), st(three[2], 2, 1)]},
    ]  # fmt: skip


def presets() -> dict[str, Any]:
    inds = []
    for ind in tables.industries():
        rows = tables.stages(ind)
        label = next(r["label_en"] for r in tables.load("industry") if r["id"] == ind)
        inds.append(
            {
                "id": ind,
                "label": label,
                "service_dist": SCENARIOS[ind].service_dist,
                "size_hours": {str(k): v for k, v in SCENARIOS[ind].size_hours.items()},
                "titles": list(TITLES.get(ind, ())),
                "stages": [
                    {"id": r.stage_id, "label": r.label_en, "pen": r.pen,
                     "position": r.position, "is_default": r.is_default,
                     "rework_pct": default_rework_pct(ind, r.stage_id)}
                    for r in rows
                ],
                "board_presets": board_presets(ind),
            }
        )  # fmt: skip
    return {
        "industries": inds,
        "defaults": {"wip": DEFAULT_WIP, "workers": DEFAULT_WORKERS, "cards": 30,
                     "seed": 20261111, "rule_set": "mild-v1"},
        "limits": LIMITS,
        "rule_sets": list(RULE_SETS),
        "horizon_h": 240,
    }  # fmt: skip
