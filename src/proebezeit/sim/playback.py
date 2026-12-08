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
    }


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
        "backlog": {"n": len(backlog), "top": [_card(c) for c in backlog[:SHOWN]]},
        "done": {"n": len(done), "top": [_card(c) for c in done[:SHOWN]]},
        "workers": frame["workers"],
        "wip": frame["wip"],
        "cfd": frame["cfd"],
        "metrics": frame["metrics"],
    }


def compact_all(frames: list[dict[str, Any]], stage_ids: tuple[str, ...]) -> list[dict[str, Any]]:
    return [compact(f, stage_ids) for f in frames]
