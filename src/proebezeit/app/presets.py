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
                     "position": r.position, "is_default": r.is_default}
                    for r in rows
                ],
            }
        )  # fmt: skip
    return {
        "industries": inds,
        "defaults": {"wip": DEFAULT_WIP, "workers": DEFAULT_WORKERS, "cards": 30,
                     "seed": 20261111, "rule_set": "mild-v1"},
        "limits": {"stages": [1, 6], "wip": [1, 20], "workers": [1, 12], "cards": [1, 200],
                   "months": [0, 600]},
        "rule_sets": list(RULE_SETS),
        "horizon_h": 240,
    }  # fmt: skip
