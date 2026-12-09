"""Compact engine frames for the corkboard (docs/04 section 7).

The board shows every card inside a stage, but at most 4 cards in Backlog and Done (then "+N more"),
so Backlog/Done are sent as counts plus their first/last ``SHOWN`` cards. All metrics come from the
engine; the client only renders (docs/04: "client renders, never computes metrics").
"""

from __future__ import annotations

from typing import Any

SHOWN = 4


def _card(c: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": c["id"],
        "size": c["size"],
        "state": c["state"],
        "worker": c["worker"],
        "attempt": c["attempt"],
        "rework": c["rework"],
        "cv": c["cv"],
        "wait": c["wait"],
        "lead": c["lead"],
        "stage_idx": c["stage_idx"],
        "age": c["age"],
    }


def id_ranges(ids: list[int]) -> list[list[int]]:
    """[3, 4, 5, 9] -> [[3, 5], [9, 9]]: every Backlog card id in a few numbers (the Backlog is
    pulled in number order, so this is normally one range)."""
    out: list[list[int]] = []
    for i in ids:
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


def compact(frame: dict[str, Any], stage_ids: tuple[str, ...]) -> dict[str, Any]:
    cols: dict[str, list[dict[str, Any]]] = {sid: [] for sid in stage_ids}
    backlog: list[dict[str, Any]] = []
    done: list[dict[str, Any]] = []
    for c in frame["cards"]:
        if c["col"] == "backlog":
            backlog.append(c)
        elif c["col"] == "done":
            done.append(c)
        else:
            cols[c["col"]].append(_card(c))
    done.sort(key=lambda c: (-(c["done_t"] or 0.0), -c["id"]))  # most recent first
    return {
        "t": frame["t"],
        "cols": cols,
        "backlog": {
            "n": len(backlog),
            "top": [_card(c) for c in backlog[:SHOWN]],
            "ranges": id_ranges([c["id"] for c in backlog]),
        },
        "done": {"n": len(done), "top": [_card(c) for c in done[:SHOWN]]},
        "workers": frame["workers"],
        "wip": frame["wip"],
        "cfd": frame["cfd"],
        "metrics": frame["metrics"],
    }


def compact_all(frames: list[dict[str, Any]], stage_ids: tuple[str, ...]) -> list[dict[str, Any]]:
    return [compact(f, stage_ids) for f in frames]


SERIES_KEYS = (
    "wip",
    "avg_wip",
    "throughput_per_h",
    "flow_eff",
    "s_up",
    "freeze_h",
    "d_cfd",
    "done",
)


def series(frames: list[dict[str, Any]], points: int = 160) -> dict[str, Any]:
    """Sample the run on a regular time grid (value of the last event at or before each time).

    A regular grid is what makes the CFD and the trend lines read smoothly (like a daily-sampled
    CFD); the values are the engine's, not interpolated.
    """
    end = float(frames[-1]["t"])
    grid = [end * k / points for k in range(points + 1)] if end > 0 else [0.0]
    out: dict[str, list[Any]] = {
        "t": [],
        "arrived": [],
        "reached": [],
        **{k: [] for k in SERIES_KEYS},
    }
    j = 0
    for t in grid:
        while j + 1 < len(frames) and frames[j + 1]["t"] <= t + 1e-12:
            j += 1
        f = frames[j]
        out["t"].append(round(t, 4))
        out["arrived"].append(f["cfd"]["arrived"])
        out["reached"].append(list(f["cfd"]["reached"]))
        m = f["metrics"]
        for k in SERIES_KEYS:
            out[k].append(m[k])
    return out
