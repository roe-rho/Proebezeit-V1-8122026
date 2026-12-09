"""Checks the hand calculations in hand_calculations.pdf against the real engine.

Run from the repository root:

    .venv\\Scripts\\python ronancalculations\\check_example.py

Every number of the worked example is computed twice: once "by hand" (the plain formulas of the
PDF, written out step by step below) and once by the simulation engine. The script prints both
side by side and stops with an error if any pair differs.
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from proebezeit.app.api import build_board  # noqa: E402
from proebezeit.app.schemas import BoardRunRequest  # noqa: E402
from proebezeit.sim import forecast as fc  # noqa: E402
from proebezeit.sim.engine import run_board  # noqa: E402

# The board of the PDF: Manufacturing, 2 stages, WIP 1, 1 seat each, 5 cards, seed 3, no CV.
REQUEST = {
    "industry_id": "manufacturing", "cards": 5, "seed": 3, "cv_stage": None, "rule_set": "mild-v1",
    "swarming": False, "block_holds_worker": True,
    "stages": [
        {"stage_id": "st_1", "kind": "mf_preparation", "name": "Preparation", "wip_limit": 1,
         "seats": 1, "rework_pct": 0, "demo_months": 0},
        {"stage_id": "st_2", "kind": "mf_production_assembly", "name": "Production/assembly",
         "wip_limit": 1, "seats": 1, "rework_pct": 0, "demo_months": 0},
    ],
}  # fmt: skip

# ---- what the PDF reads off the board, step by step (hours)
ARRIVE = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}  # closed batch: all cards in the Backlog at t = 0
ENTER = {1: 0, 2: 1, 3: 2, 4: 6, 5: 10}  # pulled into Preparation
DONE = {1: 2, 2: 3, 3: 10, 4: 12, 5: 13}  # reached Done
WORK = {1: 1 + 1, 2: 1 + 1, 3: 4 + 4, 4: 2 + 2, 5: 1 + 1}  # S = 1 h, M = 2 h, L = 4 h per stage
WIP_STEPS = [(0, 1, 1), (1, 2, 2), (2, 3, 2), (3, 6, 1), (6, 8, 2), (8, 10, 2), (10, 11, 2),
             (11, 12, 2), (12, 13, 1)]  # (from, to, cards in the stages)  # fmt: skip
FREEZE = [(4, 8, 10), (5, 11, 12)]  # (card, from, to): finished in Preparation, Assembly full
STARVED = {"S1": 0, "S2": (1 - 0) + (6 - 3)}  # S2 has nothing to pull at 0-1 and 3-6
SEATS = 2


def pct(values: list[float], q: float) -> float:
    """Linear interpolation, the formula of the PDF (same as NumPy's default)."""
    y = sorted(values)
    h = 1 + (len(y) - 1) * q
    lo = math.floor(h)
    return y[lo - 1] + (h - lo) * (y[min(lo, len(y) - 1)] - y[lo - 1])


def main() -> int:
    req = BoardRunRequest.model_validate(REQUEST)
    m = run_board(build_board(req), seed=req.seed, record=True).metrics

    T = max(DONE.values())
    lead = [DONE[k] - ARRIVE[k] for k in DONE]
    cycle = [DONE[k] - ENTER[k] for k in DONE]
    area = sum((b - a) * w for a, b, w in WIP_STEPS)
    done_steps = sorted(DONE.values())
    dcfd = sum(
        (len(DONE) - n) * (b - a)
        for n, (a, b) in enumerate(zip([0, *done_steps], done_steps, strict=False))
    )
    hand = {
        "makespan T (h)": (T, m.makespan_h),
        "throughput (cards/h)": (len(DONE) / T, m.throughput_per_h),
        "avg WIP": (area / T, m.avg_wip),
        "sum of cycle times = WIP area": (sum(cycle), area),
        "Little: TH x mean cycle": ((len(DONE) / T) * (sum(cycle) / len(cycle)), m.avg_wip),
        "lead p50 (h)": (pct(lead, 0.50), m.lead_p50),
        "lead p85 (h)": (pct(lead, 0.85), m.lead_p85),
        "lead p95 (h)": (pct(lead, 0.95), m.lead_p95),
        "cycle p50 (h)": (pct(cycle, 0.50), m.cycle_p50),
        "cycle p85 (h)": (pct(cycle, 0.85), m.cycle_p85),
        "cycle p95 (h)": (pct(cycle, 0.95), m.cycle_p95),
        "flow efficiency": (sum(WORK.values()) / sum(lead), m.flow_eff),
        "handoff freeze (card-h)": (sum(b - a for _, a, b in FREEZE), m.freeze_h),
        "S_up": (sum(STARVED.values()) / (SEATS * T), m.s_up),
        "D_CFD (item-h)": (dcfd, m.d_cfd),
        "D_CFD = sum of lead times": (sum(lead), m.d_cfd),
    }

    # ---- forecast example: history 1, 2, 0 cards per 8 h block (exact enumeration)
    hist = [1, 2, 0]
    sums = [a + b for a, b in product(hist, repeat=2)]
    exact_hm = {
        q: max(v for v in range(5) if Fraction(sum(x >= v for x in sums), 9) >= Fraction(q, 100))
        for q in fc.LIKELIHOODS
    }

    def within(k: int) -> Fraction:
        combos = list(product(hist, repeat=k))
        return Fraction(sum(sum(c) >= 3 for c in combos), len(combos))

    exact_when = {q: 8.0 * min(k for k in range(1, 12) if within(k) >= Fraction(q, 100))
                  for q in fc.LIKELIHOODS}  # fmt: skip
    mc_hm = fc.how_many(hist, 8.0, blocks=2, seed=1, frame=0, trials=100_000).values
    mc_when = fc.when(hist, 8.0, items=3, seed=1, frame=0, trials=100_000).values
    for q in fc.LIKELIHOODS:
        hand[f"How many, {q} % (cards)"] = (exact_hm[q], mc_hm[q])
        hand[f"When 3 cards, {q} % (h)"] = (exact_when[q], mc_when[q])

    bad = 0
    print(f"{'value':34} {'by hand':>12} {'engine':>12}")
    for name, (a, b) in hand.items():
        ok = math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9)
        bad += not ok
        print(f"{name:34} {float(a):12.4f} {float(b):12.4f}  {'ok' if ok else 'DIFFERENT'}")
    print("P(3 cards within k blocks):", {k: str(within(k)) for k in range(1, 7)})
    print("all equal" if not bad else f"{bad} value(s) differ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
