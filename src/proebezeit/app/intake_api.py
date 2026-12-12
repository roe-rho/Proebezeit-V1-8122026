"""JSON API of the CV intake and review (docs/03 section 2, adapted in DECISION_LOG B21-B28).

Privacy rules this layer enforces:
- The uploaded file is read into RAM (``MemoryRequest`` below: never spooled to a temp file), passed
  to the pipeline and dropped. The transcript lives only in the in-memory review session.
- Nothing personal travels in a URL: ids are random UUIDs or ``e01``-style entry ids; the CV goes in
  a POST body; the browser sends highlight offsets, never text.
- Error messages are fixed strings per code (docs/02 B2); they never echo file content.
- The workspace on disk holds ``audit.jsonl`` (codes and line numbers) and, after sealing,
  ``profile.json`` (``WorkerInputV1``). Rejecting the CV deletes the workspace and the session.
"""

from __future__ import annotations

import csv
import functools
import io
import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

from flask import Blueprint, Response, current_app, jsonify, request
from pydantic import ValidationError

from proebezeit.data.workspace import Workspaces
from proebezeit.experiments.csv_sink import safe_cell
from proebezeit.intake import catalog, ocr, pipeline
from proebezeit.intake.audit import AuditLog
from proebezeit.intake.cache import ProposalCache
from proebezeit.intake.extractors import (
    Extractor,
    ExtractorError,
    OllamaExtractor,
    RuleExtractor,
    model_status,
)
from proebezeit.intake.gate import GateError
from proebezeit.intake.review import ExtractorInfo, ReviewError, ReviewSession
from proebezeit.models.intake import EntryAction, FixRequest, NewEntryRequest
from proebezeit.models.worker_input import WorkerInputV1

bp = Blueprint("intake", __name__, url_prefix="/api/intake")

MESSAGES = {
    "E_FILE_TYPE": "File type not supported (PDF, PNG, JPG or UTF-8 text)",
    "E_FILE_SIZE": "File larger than 10 MB",
    "E_PAGES": "More than 5 pages",
    "E_IMG_SMALL": "Image too small: the long side needs at least 1000 px",
    "E_IMG_LARGE": "Image too large",
    "E_PDF_ACTIVE": "PDF contains active content (scripts, forms, attachments or actions)",
    "E_PDF_ENCRYPTED": "PDF is password-protected",
    "E_TEXT_EMPTY": "No readable text (fewer than 30 words)",
    "E_TOO_LONG": "More than 2,800 words",
    "E_OCR_TIMEOUT": "Text recognition took too long",
    "E_OCR_UNAVAILABLE": "Text recognition (Tesseract) is not installed: upload a PDF with text",
    "E_MODEL_DOWN": "Local AI not running (start Ollama) or model not pulled",
    "E_MODEL_DIGEST": "Local AI model does not match the pinned version",
    "E_AI_TIMEOUT": "Local AI timed out (600 s)",
    "E_AI_TRUNCATED": "Local AI answer cut off",
    "E_AI_SCHEMA": "Local AI answer invalid",
    "E_BUSY": "Local AI busy, try again",
    "E_VERIFY_RANGE": "Cited lines outside the entry",
    "E_CONFIRM_BLOCKED": "Fix the marked problems first (highlight the right text in the CV)",
    "E_NOT_READY": "Decide on every entry first",
    "E_OFFSET": "Highlight not valid",
    "E_SEALED": "Profile already sealed",
    "E_NOT_FOUND": "Not found",
    "E_BAD_ID": "Invalid value",
    "E_BAD_REQUEST": "Request not valid",
    "E_TOO_MANY": "Too many entries",
    "E_EXPORT_EMPTY": "Nothing to export yet",
}
SAMPLES = ("sample_de.txt", "sample_en_injection.txt", "sample_twocol_hidden.pdf")
MAX_SESSIONS = 6


@dataclass
class Job:
    job_id: str
    state: str = "running"  # running | done | error
    stage: str = "gate"
    done: int = 0
    total: int = 0
    cv_id: str | None = None
    error: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)


_lock = threading.Lock()
_edit_lock = threading.Lock()  # one review change at a time (the server is threaded)
_jobs: OrderedDict[str, Job] = OrderedDict()
_sessions: OrderedDict[str, ReviewSession] = OrderedDict()


def _err(code: str, status: int = 400) -> tuple[Response, int]:
    return jsonify({"error": code, "message": MESSAGES.get(code, code)}), status


def _workspaces() -> Workspaces:
    return Workspaces(Path(current_app.config["PZ_WORKSPACES"]))


def _session(cv_id: str) -> ReviewSession:
    with _lock:
        s = _sessions.get(cv_id)
    if s is None:
        raise ReviewError("E_NOT_FOUND", status=404)
    return s


def serialised(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Run a mutating review route under ``_edit_lock``: a double click cannot interleave two
    read-modify-write steps on one session."""

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        with _edit_lock:
            return fn(*args, **kwargs)

    return wrapper


def _remember(s: ReviewSession) -> None:
    with _lock:
        _sessions[s.cv_id] = s
        while len(_sessions) > MAX_SESSIONS:  # oldest unsealed review is dropped from RAM
            _sessions.popitem(last=False)


def make_extractor(engine: str) -> Extractor:
    if engine == "rules":
        return RuleExtractor()
    if engine == "ollama":
        return OllamaExtractor()
    raise ReviewError("E_BAD_ID", status=400)


def _run(job: Job, data: bytes, filename: str, engine: str, reference: date, skip_cache: bool,
         ws_root: Path, cache_root: Path) -> None:  # fmt: skip
    """Background thread: extraction for one upload. ``data`` is dropped when it returns."""

    def progress(stage: str, done: int, total: int) -> None:
        job.stage, job.done, job.total = stage, done, total

    ws = Workspaces(ws_root)
    ws_id = ws.create()
    audit = AuditLog(ws.path(ws_id) / "audit.jsonl")
    cv_id = str(uuid.uuid4())
    try:
        ex = make_extractor(engine)
        if isinstance(ex, OllamaExtractor):
            ex.check()
        res = pipeline.extract(data, filename, ex, reference,
                               cache=None if skip_cache else ProposalCache(cache_root),
                               progress=progress)  # fmt: skip
    except (GateError, ExtractorError) as e:
        ws.delete(ws_id)  # a refused file leaves nothing behind
        job.state, job.error = "error", e.code
        return
    except Exception:  # noqa: BLE001 - never leak a traceback (it may quote CV text)
        ws.delete(ws_id)
        job.state, job.error = "error", "E_BAD_REQUEST"
        return
    audit.append("cv.uploaded", cv_id=cv_id, kind=res.transcript.source,
                 lines=len(res.transcript.lines), words=res.transcript.word_count,
                 reference_date=reference.isoformat())  # fmt: skip
    for c in res.calls:
        audit.append("ai.call", cv_id=cv_id, duration_ms=c.duration_ms,
                     prompt_tokens=c.prompt_tokens, output_tokens=c.output_tokens,
                     done_reason=c.done_reason)  # fmt: skip
    for entry_id, code in res.failures:
        audit.append("ai.failed", cv_id=cv_id, entry=entry_id, code=code)
    audit.append("entries.proposed", cv_id=cv_id, engine=ex.name, cache_hit=res.cache_hit,
                 entries=[[e.entry_id, e.line_start, e.line_end, list(e.error_codes)]
                          for e in res.entries])  # fmt: skip
    session = ReviewSession(
        cv_id=cv_id, workspace_id=ws_id, cv_sha256=res.cv_sha256, reference_date=reference,
        transcript=res.transcript, entries={e.entry_id: e for e in res.entries},
        extractor=ExtractorInfo(ex.name, ex.model_tag, ex.model_digest, ex.prompt_version,
                                dict(ex.options)),
        audit=audit, cache_hit=res.cache_hit,
    )  # fmt: skip
    _remember(session)
    job.cv_id, job.state, job.stage = cv_id, "done", "review"
    job.detail = {"failures": len(res.failures), "cache_hit": res.cache_hit}


def _start(data: bytes, filename: str) -> tuple[Response, int]:
    form = request.form
    engine = form.get("engine", "ollama")
    if engine not in ("rules", "ollama"):
        return _err("E_BAD_ID")
    try:
        reference = date.fromisoformat(form.get("reference_date") or date.today().isoformat())
    except ValueError:
        return _err("E_BAD_ID")
    if not (date(1990, 1, 1) <= reference <= date(2100, 1, 1)):
        return _err("E_BAD_ID")
    job = Job(job_id=str(uuid.uuid4()))
    with _lock:
        if sum(1 for j in _jobs.values() if j.state == "running") >= 3:  # G13: queue of 3
            return _err("E_BUSY", 429)
        _jobs[job.job_id] = job
        while len(_jobs) > 50:
            _jobs.popitem(last=False)
    args = (
        job,
        data,
        filename,
        engine,
        reference,
        form.get("skip_cache") == "1",
        Path(current_app.config["PZ_WORKSPACES"]),
        Path(current_app.config["PZ_CACHE"]),
    )
    threading.Thread(target=_run, args=args, daemon=True).start()  # fmt: skip
    return jsonify({"job_id": job.job_id}), 202


# ---------------------------------------------------------------------------- routes
@bp.errorhandler(ReviewError)
def _review_error(e: ReviewError) -> tuple[Response, int]:
    return _err(e.code, e.status)


@bp.errorhandler(ValidationError)
def _validation_error(e: ValidationError) -> tuple[Response, int]:
    return _err("E_BAD_REQUEST", 400)


@bp.get("/status")
def status() -> Response:
    return jsonify({
        "model": model_status(), "ocr": ocr.available(),
        "engines": [{"id": "ollama", "label": "Local AI (Qwen3 4B, on this computer)"},
                    {"id": "rules", "label": "Rules only (no AI)"}],
        "samples": list(SAMPLES), "today": date.today().isoformat(),
        "categories": [{"id": c.id, "label": c.label_en, "pen": c.pen}
                       for c in catalog.categories()],
    })  # fmt: skip


@bp.post("/cv")
def upload() -> tuple[Response, int]:
    f = request.files.get("file")
    if f is None or not f.filename:
        return _err("E_BAD_REQUEST")
    data = f.stream.read()
    name = Path(f.filename).name[-120:]
    return _start(data, name)


@bp.post("/sample/<name>")
def sample(name: str) -> tuple[Response, int]:
    if name not in SAMPLES:
        return _err("E_NOT_FOUND", 404)
    data = resources.files("proebezeit.intake.samples").joinpath(name).read_bytes()
    return _start(data, name)


@bp.get("/jobs/<job_id>")
def job_status(job_id: str) -> tuple[Response, int] | Response:
    with _lock:
        job = _jobs.get(job_id)
    if job is None:
        return _err("E_NOT_FOUND", 404)
    return jsonify({
        "job_id": job.job_id, "state": job.state, "stage": job.stage, "done": job.done,
        "total": job.total, "cv_id": job.cv_id, "error": job.error,
        "message": MESSAGES.get(job.error or "", None), **job.detail,
    })  # fmt: skip


@bp.get("/cv/<cv_id>")
def review_state(cv_id: str) -> Response:
    return jsonify(_session(cv_id).view())


def _body(model: type[Any]) -> Any:
    raw = request.get_json(silent=True)
    if not isinstance(raw, dict):
        raise ReviewError("E_BAD_REQUEST", status=400)
    return model.model_validate(_lists_to_tuples(raw))


def _lists_to_tuples(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: _lists_to_tuples(x) for k, x in v.items()}
    if isinstance(v, list):
        return tuple(_lists_to_tuples(x) for x in v)
    return v


@bp.post("/cv/<cv_id>/entries/<entry_id>/action")
@serialised
def entry_action(cv_id: str, entry_id: str) -> Response:
    s = _session(cv_id)
    s.act(entry_id, _body(EntryAction))
    return jsonify(s.view())


@bp.post("/cv/<cv_id>/entries/<entry_id>/fix")
@serialised
def entry_fix(cv_id: str, entry_id: str) -> Response:
    s = _session(cv_id)
    s.fix(entry_id, _body(FixRequest))
    return jsonify(s.view())


@bp.post("/cv/<cv_id>/entries")
@serialised
def entry_add(cv_id: str) -> Response:
    s = _session(cv_id)
    s.add(_body(NewEntryRequest))
    return jsonify(s.view())


@bp.post("/cv/<cv_id>/acknowledge")
@serialised
def acknowledge(cv_id: str) -> Response:
    s = _session(cv_id)
    s.acknowledge()
    return jsonify(s.view())


@bp.post("/cv/<cv_id>/seal")
@serialised
def seal(cv_id: str) -> Response:
    s = _session(cv_id)
    s.seal(_workspaces().path(s.workspace_id))
    return jsonify(s.view())


@bp.post("/cv/<cv_id>/reject")
@serialised
def reject(cv_id: str) -> Response:
    s = _session(cv_id)
    if s.sealed is not None:
        raise ReviewError("E_SEALED", status=409)
    with _lock:
        _sessions.pop(cv_id, None)
    _workspaces().delete(s.workspace_id)  # transcript, entries and audit log are all gone
    return Response(status=204)


def _profiles() -> list[tuple[str, WorkerInputV1]]:
    ws = _workspaces()
    out = []
    for ws_id in ws.list():
        p = ws.root / ws_id / "profile.json"
        if p.is_file():
            try:
                out.append((ws_id, WorkerInputV1.model_validate_json(p.read_bytes())))
            except ValidationError:
                continue
    return out


@bp.get("/profiles")
def profiles() -> Response:
    rows = []
    for ws_id, p in _profiles():
        roles = sorted(p.matrix.occupations)
        rows.append({
            "workspace_id": ws_id, "worker_id": p.worker_id, "sha256": p.profile_sha256,
            "sealed_at": p.sealed_at, "review_status": p.review_status, "roles": roles,
            "months": {k: v.months for k, v in p.matrix.occupations.items()},
            "engine": p.seal.model_tag,
        })  # fmt: skip
    rows.sort(key=lambda r: str(r["sealed_at"] or ""), reverse=True)
    return jsonify(rows)


@bp.get("/profiles/<worker_id>")
def profile(worker_id: str) -> tuple[Response, int] | Response:
    for _, p in _profiles():
        if p.worker_id == worker_id:
            return jsonify(p.model_dump(mode="json"))
    return _err("E_NOT_FOUND", 404)


def _csv(rows: list[list[Any]], name: str) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    for r in rows:
        w.writerow([safe_cell(c) for c in r])
    resp = Response("﻿" + buf.getvalue(), mimetype="text/csv; charset=utf-8")
    resp.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return resp


@bp.get("/cv/<cv_id>/export/<table>")
def export(cv_id: str, table: str) -> tuple[Response, int] | Response:
    """CSV of entries, matrix, stage fits or the audit log: ids, ranges, codes, numbers; no CV text."""
    s = _session(cv_id)
    v = s.view()
    if table == "entries.csv":
        head = ["schema_version", "entry_id", "status", "line_start", "line_end", "entry_type",
                "employment_type", "role_category_id", "category_verified", "months",
                "year_only", "origin", "edited", "error_codes"]  # fmt: skip
        rows = [[ "ProposedEntryV1", e["entry_id"], e["status"], e["line_start"], e["line_end"],
                  e["entry_type"], e["employment_type"], e["role_category_id"] or "",
                  e["category_verified"], e["months"] or "", e["year_only"], e["origin"],
                  e["edited"], " ".join(e["error_codes"])] for e in v["entries"]]  # fmt: skip
    elif table == "matrix.csv":
        head = ["schema_version", "item", "months", "recency_months", "evidence_level",
                "corroboration_count"]  # fmt: skip
        rows = [
            [
                "ProfileMatrixV1",
                k,
                m["months"],
                m["recency_months"],
                m["evidence_level"],
                m["corroboration_count"],
            ]
            for k, m in v["matrix"]["occupations"].items()
        ]
        rows.append(["ProfileMatrixV1", "variety_count", v["matrix"]["variety_count"], "", "", ""])
        rows.append(["ProfileMatrixV1", "variety_hhi_ppm", v["matrix"]["variety_hhi_ppm"], "",
                     "", ""])  # fmt: skip
    elif table == "stage_fits.csv":
        head = ["schema_version", "industry_id", "stage_id", "stage_months", "status",
                "factor_milli_off", "factor_milli_mild", "factor_milli_steep"]  # fmt: skip
        rows = [["StageFitV1", ind["industry_id"], st["stage_id"], st["months"], st["status"],
                 st["factor_milli"]["off-v1"], st["factor_milli"]["mild-v1"],
                 st["factor_milli"]["steep-v1"]]
                for ind in v["stages"] for st in ind["stages"]]  # fmt: skip
    elif table == "audit.jsonl":
        p = _workspaces().path(s.workspace_id) / "audit.jsonl"
        resp = Response(p.read_bytes(), mimetype="application/x-ndjson")
        resp.headers["Content-Disposition"] = 'attachment; filename="audit.jsonl"'
        return resp
    else:
        return _err("E_NOT_FOUND", 404)
    s.audit.append("export.csv", actor="reviewer", cv_id=cv_id, table=table)
    return _csv([head, *rows], table)
