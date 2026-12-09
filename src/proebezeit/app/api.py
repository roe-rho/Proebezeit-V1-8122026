"""JSON API of the board lab: presets, runs (frames + metrics), CSV export."""

from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import uuid
from collections import OrderedDict
from typing import Any

from flask import Blueprint, Response, jsonify, request
from pydantic import ValidationError

from proebezeit.app.presets import presets
from proebezeit.app.schemas import BoardRunRequest, ForecastQuery, RenameRequest
from proebezeit.data import tables
from proebezeit.experiments.csv_sink import table_csv
from proebezeit.experiments.profiles import demo_worker
from proebezeit.experiments.rotation import cv_seat, place
from proebezeit.models.sim import BoardConfig, StageConfig
from proebezeit.sim import forecast as fc
from proebezeit.sim.engine import RunResult, run_board
from proebezeit.sim.playback import compact_all, series
from proebezeit.sim.scenarios import SCENARIOS

bp = Blueprint("api", __name__, url_prefix="/api")
MAX_RUNS = 8
_runs: OrderedDict[str, dict[str, Any]] = OrderedDict()
_lock = threading.Lock()
# Timeline CSV: (frame metric, column title, scale, decimals). Shares are written as percent.
TIMELINE = (
    ("done", "done (cards)", 1, 0), ("wip", "WIP now (cards)", 1, 0),
    ("throughput_per_h", "throughput (cards/h)", 1, 3), ("avg_wip", "avg WIP (cards)", 1, 2),
    ("lead_p85", "lead time p85 (h)", 1, 1), ("cycle_p85", "cycle time p85 (h)", 1, 1),
    ("flow_eff", "flow efficiency (%)", 100, 1), ("s_up", "S_up starved (%)", 100, 1),
    ("freeze_h", "handoff freeze (card-h)", 1, 1), ("d_cfd", "D_CFD (item-h)", 1, 0),
    ("rework", "rework returns", 1, 0), ("block_h", "blocked (card-h)", 1, 1),
)  # fmt: skip


def rnd(x: Any, decimals: int, scale: float = 1) -> Any:
    """Readable numbers for the board lab CSV; None/NaN stay empty."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    v = round(float(x) * scale, decimals)
    return int(v) if decimals == 0 else v


def clean(value: Any) -> Any:
    """JSON has no NaN/inf: turn them into null."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [clean(v) for v in value]
    return value


def _error(code: str, message: str, status: int = 400) -> tuple[Response, int]:
    return jsonify({"error": code, "message": message}), status


def build_board(req: BoardRunRequest) -> BoardConfig:
    """Editor stages -> engine board. Engine tables are keyed by the stable stage ids; the
    scenario's own rework rule is replaced by each stage's rework chance (DECISION_LOG B16)."""
    if req.industry_id not in tables.industries():
        raise ValueError(f"unknown industry {req.industry_id!r}")
    kinds = {r.stage_id: r for r in tables.stages(req.industry_id)}
    unknown = [s.kind for s in req.stages if not s.is_custom and s.kind not in kinds]
    if unknown:
        raise ValueError(f"unknown stage types for {req.industry_id}: {unknown}")
    scenario = SCENARIOS[req.industry_id].model_copy(
        update={"rework_from": None, "rework_to": None, "rework_p": 0.0}
    )
    stages = tuple(
        StageConfig(stage_id=s.stage_id, label=s.name, wip_limit=s.wip_limit, workers=s.seats,
                    pen=s.pen if s.is_custom else kinds[s.kind].pen,
                    rework_p=s.rework_pct / 100 if i else None)
        for i, s in enumerate(req.stages)
    )  # fmt: skip
    cfg = BoardConfig(
        industry_id=req.industry_id, stages=stages, scenario=scenario, cards=req.cards,
        swarming=req.swarming, block_holds_worker=req.block_holds_worker,
    )  # fmt: skip
    if req.cv_stage is not None:
        # custom stages have no stage type, so the CV profile has nothing to say about them
        worker = demo_worker({s.kind: s.demo_months for s in req.stages if not s.is_custom})
        seat = cv_seat(worker, cfg, req.cv_stage, req.rule_set,
                       kinds={s.stage_id: None if s.is_custom else s.kind for s in req.stages})  # fmt: skip
        cfg = place(cfg, seat)
    return cfg


def topology_hash(req: BoardRunRequest) -> str:
    """Short hash of everything that changes the simulation except the seed. Stage names and
    stage ids are left out, so renaming a stage keeps the hash (and the run) the same."""
    cv_pos = None if req.cv_stage is None else [s.stage_id for s in req.stages].index(req.cv_stage)
    data = {
        "industry": req.industry_id, "cards": req.cards, "cv_pos": cv_pos,
        "rule_set": req.rule_set if req.cv_stage else None, "swarming": req.swarming,
        "block_holds_worker": req.block_holds_worker,
        "stages": [["custom" if s.is_custom else s.kind, s.wip_limit, s.seats, s.rework_pct,
                    s.demo_months if req.cv_stage and not s.is_custom else 0]
                   for s in req.stages],
    }  # fmt: skip
    canon = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()[:8]


@bp.get("/health")
def health() -> Response:
    return jsonify({"status": "ok"})


@bp.get("/board/presets")
def board_presets() -> Response:
    return jsonify(presets())


@bp.post("/board/runs")
def create_run() -> Any:
    try:
        req = BoardRunRequest.model_validate(request.get_json(force=True, silent=False))
        cfg = build_board(req)
    except ValidationError as e:
        return _error("E_VALIDATION", "; ".join(err["msg"] for err in e.errors()))
    except (ValueError, KeyError) as e:
        return _error("E_VALIDATION", str(e))
    result: RunResult = run_board(cfg, seed=req.seed, record=True)
    ids = cfg.stage_ids()
    frames = compact_all(result.frames, tuple(ids))
    run_id = str(uuid.uuid4())
    cv = next((w for w in cfg.seats() if w.is_cv), None)
    topo = topology_hash(req)
    payload = {
        "run_id": run_id,
        "industry_id": cfg.industry_id,
        "seed": req.seed,
        "topology": topo,
        "cards": cfg.cards,
        "horizon_h": cfg.horizon_h,
        "columns": [
            {"id": s.stage_id, "label": s.label, "pen": s.pen, "kind": r.kind,
             "wip_limit": s.wip_limit, "seats": s.workers, "rework_pct": r.rework_pct}
            for s, r in zip(cfg.stages, req.stages, strict=True)
        ],
        "cv": None if cv is None else {
            "home": cv.home, "factors_milli": cv.factors_milli, "swarm_to": list(cv.swarm_to),
            "rule_set": req.rule_set,
        },
        "swarming": cfg.swarming,
        "frames": frames,
        "series": series(result.frames),
        "card_records": result.cards,
        "final": result.metrics.model_dump(mode="json"),
        "worker_times": result.worker_times,
    }  # fmt: skip
    payload = clean(payload)
    with _lock:
        _runs[run_id] = {"req": req, "cfg": cfg, "result": result, "frames": frames,
                         "topology": topo, "names": {s.stage_id: s.name for s in req.stages}}  # fmt: skip
        while len(_runs) > MAX_RUNS:
            _runs.popitem(last=False)
    return jsonify(payload)


_UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


def _get_run(run_id: str) -> dict[str, Any] | None:
    if not _UUID4.match(run_id):
        return None
    with _lock:
        return _runs.get(run_id)


@bp.patch("/board/runs/<run_id>/names")
def rename_stages(run_id: str) -> Any:
    """Display names only: the run is not repeated and its numbers do not change."""
    run = _get_run(run_id)
    if run is None:
        return _error("E_NOT_FOUND", "unknown run", 404)
    try:
        req = RenameRequest.model_validate(request.get_json(force=True, silent=False))
    except ValidationError as e:
        return _error("E_VALIDATION", "; ".join(err["msg"] for err in e.errors()))
    with _lock:
        names = run["names"]
        if set(req.names) - set(names):
            return _error("E_VALIDATION", "unknown stage id")
        names.update(req.names)
        return jsonify({"names": dict(names)})


FORECAST_BLOCK_H = 8.0  # one block of history = 8 simulated hours (a working day)


@bp.get("/board/runs/<run_id>/forecast")
def run_forecast(run_id: str) -> Any:
    """Monte Carlo from the throughput up to frame ``frame``; also returns what really happened
    in this simulated run afterwards, so the spread can be compared with the outcome."""
    run = _get_run(run_id)
    if run is None:
        return _error("E_NOT_FOUND", "unknown run", 404)
    try:
        q = ForecastQuery.model_validate(dict(request.args))
    except ValidationError as e:
        return _error("E_VALIDATION", "; ".join(err["msg"] for err in e.errors()))
    frames = run["frames"]
    if q.frame >= len(frames):
        return _error("E_VALIDATION", "frame out of range")
    now = float(frames[q.frame]["t"])
    result: RunResult = run["result"]
    finished = sorted(float(c["done_t"]) for c in result.cards if c["done_t"] is not None)
    done_now = sum(1 for t in finished if t <= now + 1e-9)
    history = fc.history_blocks([t for t in finished if t <= now + 1e-9], now, FORECAST_BLOCK_H)
    seed = int(run["req"].seed)
    actual: float | None
    if q.mode == "when":
        assert q.items is not None
        f = fc.when(history, FORECAST_BLOCK_H, q.items, seed, q.frame)
        k = done_now + q.items  # the k-th finished card ends the forecast
        actual = finished[k - 1] - now if k <= len(finished) else None
    else:
        assert q.blocks is not None
        f = fc.how_many(history, FORECAST_BLOCK_H, q.blocks, seed, q.frame)
        end = now + q.blocks * FORECAST_BLOCK_H
        actual = float(sum(1 for t in finished if now + 1e-9 < t <= end + 1e-9))
    return jsonify({
        "mode": f.mode, "ok": f.ok, "reason": f.reason, "now_h": now, "done_now": done_now,
        "remaining": len(result.cards) - done_now, "block_h": f.block_h, "history": list(f.history),
        "trials": f.trials, "values": {str(k): None if math.isinf(v) else v for k, v in f.values.items()},
        "histogram": [list(x) for x in f.histogram], "not_reached": f.not_reached,
        "items": q.items, "blocks": q.blocks, "actual": actual,
    })  # fmt: skip


@bp.get("/board/runs/<run_id>/csv")
def run_csv(run_id: str) -> Any:
    run = _get_run(run_id)
    if run is None:
        return _error("E_NOT_FOUND", "unknown run", 404)
    table = request.args.get("table", "summary")
    cfg: BoardConfig = run["cfg"]
    result: RunResult = run["result"]
    ids = cfg.stage_ids()
    names: dict[str, str] = run["names"]
    req: BoardRunRequest = run["req"]
    m = result.metrics
    rows: list[dict[str, Any]]
    if table == "summary":
        # long format: one readable row per measure (the experiment CSVs keep the wide format)
        cols = ["metric", "value", "unit", "meaning"]
        rows = [
            {"metric": "run id", "value": run_id}, {"metric": "industry", "value": cfg.industry_id},
            {"metric": "seed", "value": req.seed},
            {"metric": "topology", "value": run["topology"], "meaning": "hash of stages, WIP, seats, rework, CV settings (not names)"},
            {"metric": "outcome", "value": m.outcome.value},
            {"metric": "cards done", "value": m.cards_done, "unit": "cards", "meaning": f"of {cfg.cards}"},
            {"metric": "makespan", "value": rnd(m.makespan_h, 1), "unit": "h", "meaning": "time until the last card was done"},
            {"metric": "throughput", "value": rnd(m.throughput_per_h, 3), "unit": "cards/h"},
            {"metric": "average WIP", "value": rnd(m.avg_wip, 2), "unit": "cards", "meaning": "cards inside the stages, time-averaged"},
            *({"metric": f"lead time {q}", "value": rnd(getattr(m, f"lead_{q}"), 1), "unit": "h", "meaning": "Backlog to Done"} for q in ("p50", "p85", "p95")),
            *({"metric": f"cycle time {q}", "value": rnd(getattr(m, f"cycle_{q}"), 1), "unit": "h", "meaning": "first stage to Done"} for q in ("p50", "p85", "p95")),
            {"metric": "flow efficiency", "value": rnd(m.flow_eff, 1, 100), "unit": "%", "meaning": "working time / lead time of finished cards"},
            {"metric": "S_up starved", "value": rnd(m.s_up, 1, 100), "unit": "%", "meaning": "share of staffed time seats had nothing to pull"},
            {"metric": "handoff freeze", "value": rnd(m.freeze_h, 1), "unit": "card-h", "meaning": "finished cards waiting for a downstream slot"},
            {"metric": "D_CFD", "value": rnd(m.d_cfd, 0), "unit": "item-h", "meaning": "area between arrivals and Done"},
            {"metric": "rework returns", "value": m.rework_count, "unit": "cards"},
            {"metric": "blocked time", "value": rnd(m.block_h, 1), "unit": "card-h"},
            {"metric": "Little's law gap", "value": rnd(m.littles_law_err, 4, 100), "unit": "%", "meaning": "|avg WIP x makespan - sum of cycle times| / sum of cycle times; ~0 = consistent"},
            *({"metric": f"utilisation {names[s]}", "value": rnd(m.stage_util.get(s), 1, 100), "unit": "%", "meaning": f"busy share of home seats ({s})"} for s in ids),
            *({"metric": f"S_up {names[s]}", "value": rnd(m.stage_s_up.get(s), 1, 100), "unit": "%", "meaning": f"starved share of home seats ({s})"} for s in ids),
        ]  # fmt: skip
        body = table_csv(cols, rows)
    elif table == "stages":
        cols = ["stageId", "stageName", "stageType", "position", "wipLimit", "seatCount",
                "reworkPct", "topology"]  # fmt: skip
        rows = [
            {"stageId": s.stage_id, "stageName": names[s.stage_id], "stageType": s.kind,
             "position": i + 1, "wipLimit": s.wip_limit, "seatCount": s.seats,
             "reworkPct": s.rework_pct, "topology": run["topology"]}
            for i, s in enumerate(req.stages)
        ]  # fmt: skip
        body = table_csv(cols, rows)
    elif table == "timeline":
        label = {s: f"{names[s]} ({s})" for s in ids}
        cols = ["event", "hour", "arrived", *(f"reached {label[s]}" for s in ids), "done",
                *(f"WIP {label[s]}" for s in ids), *(t for _, t, _, _ in TIMELINE[1:])]  # fmt: skip
        rows = []
        for n, f in enumerate(run["frames"]):
            r: dict[str, Any] = {"event": n, "hour": rnd(f["t"], 2), "arrived": f["cfd"]["arrived"],
                                 "done": f["cfd"]["done"]}  # fmt: skip
            for i, s in enumerate(ids):
                r[f"reached {label[s]}"] = f["cfd"]["reached"][i]
                r[f"WIP {label[s]}"] = f"{f['wip'][s][0]}/{f['wip'][s][1]}"
            for key, title, scale, dec in TIMELINE[1:]:
                r[title] = rnd(f["metrics"][key], dec, scale)
            rows.append(r)
        body = table_csv(cols, rows)
    elif table == "workers":
        states = ("busy", "swarming", "held", "wip_capped", "starved", "no_work_left")
        T = m.makespan_h or 1.0
        cols = ["seat", "home stage", "CV seat", *(f"{s} (h)" for s in states),
                *(f"{s} (%)" for s in states)]  # fmt: skip
        rows = [
            {"seat": w.worker_id, "home stage": f"{names[w.home]} ({w.home})", "CV seat": "yes" if w.is_cv else "no",
             **{f"{s} (h)": rnd(result.worker_times[w.worker_id][s], 2) for s in states},
             **{f"{s} (%)": rnd(result.worker_times[w.worker_id][s] / T, 1, 100) for s in states}}
            for w in cfg.seats()
        ]  # fmt: skip
        body = table_csv(cols, rows)
    else:
        return _error("E_VALIDATION", "table must be summary, stages, timeline or workers")
    name = f"proebezeit_{cfg.industry_id}_seed{run['req'].seed}_{table}.csv"
    return Response(
        body, mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )  # fmt: skip


@bp.errorhandler(400)
def _bad_request(_e: Exception) -> Any:
    return _error("E_VALIDATION", "malformed request")
