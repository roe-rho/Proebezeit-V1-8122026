"""JSON API of the board lab: presets, runs (frames + metrics), CSV export."""

from __future__ import annotations

import math
import re
import threading
import uuid
from collections import OrderedDict
from typing import Any

from flask import Blueprint, Response, jsonify, request
from pydantic import ValidationError

from proebezeit.app.presets import presets
from proebezeit.app.schemas import BoardRunRequest
from proebezeit.data import tables
from proebezeit.experiments.csv_sink import header, row, table_csv
from proebezeit.experiments.profiles import demo_worker
from proebezeit.experiments.rotation import cv_seat, place
from proebezeit.models.sim import BoardConfig
from proebezeit.sim.engine import RunResult, run_board
from proebezeit.sim.playback import compact_all, series
from proebezeit.sim.scenarios import industry_board

bp = Blueprint("api", __name__, url_prefix="/api")
MAX_RUNS = 8
_runs: OrderedDict[str, dict[str, Any]] = OrderedDict()
_lock = threading.Lock()
FRAME_METRICS = ("done", "throughput_per_h", "avg_wip", "flow_eff", "freeze_h", "s_up", "d_cfd",
                 "rework", "block_h")  # fmt: skip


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
    if req.industry_id not in tables.industries():
        raise ValueError(f"unknown industry {req.industry_id!r}")
    base = industry_board(req.industry_id, [s.stage_id for s in req.stages], cards=req.cards)
    by_id = {s.stage_id: s for s in req.stages}
    stages = tuple(
        st.model_copy(update={"wip_limit": by_id[st.stage_id].wip_limit,
                              "workers": by_id[st.stage_id].workers})
        for st in base.stages
    )  # fmt: skip
    cfg = BoardConfig.model_validate(
        {**base.model_dump(), "stages": [s.model_dump() for s in stages],
         "swarming": req.swarming, "block_holds_worker": req.block_holds_worker}
    )  # fmt: skip
    if req.cv_stage is not None:
        worker = demo_worker({s.stage_id: s.demo_months for s in req.stages})
        cfg = place(cfg, cv_seat(worker, cfg, req.cv_stage, req.rule_set))
    return cfg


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
    payload = {
        "run_id": run_id,
        "industry_id": cfg.industry_id,
        "seed": req.seed,
        "cards": cfg.cards,
        "horizon_h": cfg.horizon_h,
        "columns": [{"id": s.stage_id, "label": s.label, "pen": s.pen} for s in cfg.stages],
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
        _runs[run_id] = {"req": req, "cfg": cfg, "result": result, "frames": frames}
        while len(_runs) > MAX_RUNS:
            _runs.popitem(last=False)
    return jsonify(payload)


_UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


@bp.get("/board/runs/<run_id>/csv")
def run_csv(run_id: str) -> Any:
    if not _UUID4.match(run_id):
        return _error("E_NOT_FOUND", "unknown run", 404)
    with _lock:
        run = _runs.get(run_id)
    if run is None:
        return _error("E_NOT_FOUND", "unknown run", 404)
    table = request.args.get("table", "summary")
    cfg: BoardConfig = run["cfg"]
    result: RunResult = run["result"]
    ids = cfg.stage_ids()
    lead = ("run_id", "industry_id")
    if table == "summary":
        cols = header(ids, lead=lead)
        body = table_csv(cols, [dict(zip(cols, row(result.metrics, 0, ids, (run_id, cfg.industry_id)),
                                         strict=True))])  # fmt: skip
    elif table == "timeline":
        cols = ["t", "arrived", *(f"reached__{s}" for s in ids), "done_cum",
                *(f"wip__{s}" for s in ids), *FRAME_METRICS]  # fmt: skip
        rows = []
        for f in run["frames"]:
            r: dict[str, Any] = {"t": float(f["t"]), "arrived": f["cfd"]["arrived"],
                                 "done_cum": f["cfd"]["done"]}  # fmt: skip
            for i, s in enumerate(ids):
                r[f"reached__{s}"] = f["cfd"]["reached"][i]
                r[f"wip__{s}"] = f["wip"][s][0]
            r.update({k: f["metrics"][k] for k in FRAME_METRICS})
            rows.append(r)
        body = table_csv(cols, rows)
    elif table == "workers":
        states = ("busy", "swarming", "held", "wip_capped", "starved", "no_work_left")
        cols = ["worker_id", "home", "is_cv", *(f"{s}_h" for s in states)]
        rows = [
            {"worker_id": w.worker_id, "home": w.home, "is_cv": w.is_cv,
             **{f"{s}_h": float(result.worker_times[w.worker_id][s]) for s in states}}
            for w in cfg.seats()
        ]  # fmt: skip
        body = table_csv(cols, rows)
    else:
        return _error("E_VALIDATION", "table must be summary, timeline or workers")
    name = f"proebezeit_{cfg.industry_id}_seed{run['req'].seed}_{table}.csv"
    return Response(
        body, mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )  # fmt: skip


@bp.errorhandler(400)
def _bad_request(_e: Exception) -> Any:
    return _error("E_VALIDATION", "malformed request")
