"""Human-in-the-loop review of one CV (docs/02 A3 Screen 2, DECISION_LOG C4, C5, M1, M2, B27).

Rules that keep the human in charge (and make rubber-stamping hard):
- Nothing is pre-confirmed. Every entry must be confirmed or rejected one by one; there is no
  "confirm all". Any change to an entry sends it back to *proposed*, so it must be confirmed again.
- An entry with a blocking error (lines outside the entry, no title words, dates missing or in the
  wrong order) cannot be confirmed until the reviewer fixes it by highlighting the CV.
- The reviewer never types: fixes are offsets into the transcript (the server slices the text),
  categories and types are enums. A category is verified only if one of its keywords is in the cited
  or highlighted text; an unverified category never feeds speed factors.
- If the CV contains hidden or obfuscated text, the reviewer must acknowledge having seen it before
  sealing.
- Every action is appended to the hash-chained audit log (ids, line numbers and codes only) and to
  the confirmation log whose hash is part of the seal.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from proebezeit.data import tables
from proebezeit.data.hashing import sha256_canonical
from proebezeit.data.stage_fit import RULE_SETS, all_stage_fits
from proebezeit.intake import catalog, matrix
from proebezeit.intake.audit import AuditLog
from proebezeit.intake.dates import YM
from proebezeit.intake.extractors import RuleExtractor
from proebezeit.intake.offsets import OffsetError, slice_lines
from proebezeit.intake.verifier import Pair, build_entry, cited_text, from_pointers
from proebezeit.models.intake import (
    EntryAction,
    EntryStatus,
    FixRequest,
    Highlight,
    Line,
    LineFlag,
    NewEntryRequest,
    ProposedEntry,
    Transcript,
)
from proebezeit.models.worker_input import SealInfo, WorkerInputV1

ATTENTION_FLAGS = frozenset(
    {LineFlag.HIDDEN_COLOR, LineFlag.TINY, LineFlag.OFF_PAGE, LineFlag.UNUSUAL_CHARS}
)
MAX_ENTRIES = 99


class ReviewError(ValueError):
    def __init__(self, code: str, detail: str = "", status: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class ExtractorInfo:
    name: str
    model_tag: str
    model_digest: str
    prompt_version: str
    options: dict[str, int | bool]


@dataclass
class ReviewSession:
    cv_id: str
    workspace_id: str
    cv_sha256: str
    reference_date: date
    transcript: Transcript  # RAM only
    entries: dict[str, ProposedEntry]
    extractor: ExtractorInfo
    audit: AuditLog
    cache_hit: bool = False
    acknowledged_flags: bool = False
    confirmation_log: list[dict[str, Any]] = field(default_factory=list)
    overrides: dict[str, dict[str, str]] = field(default_factory=dict)  # RAM only: sliced text
    sealed: WorkerInputV1 | None = None

    # ---------------------------------------------------------------- helpers
    @property
    def reference(self) -> YM:
        return (self.reference_date.year, self.reference_date.month)

    @property
    def lines(self) -> Mapping[int, Line]:
        return {ln.n: ln for ln in self.transcript.lines}

    def _entry(self, entry_id: str) -> ProposedEntry:
        e = self.entries.get(entry_id)
        if e is None:
            raise ReviewError("E_NOT_FOUND", status=404)
        return e

    def _open(self) -> None:
        if self.sealed is not None:
            raise ReviewError("E_SEALED", status=409)

    def _log(self, op: str, **detail: Any) -> None:
        self.confirmation_log.append({"op": op, **detail})
        self.audit.append(f"entry.{op}" if "entry" in detail else op, actor="reviewer",
                          cv_id=self.cv_id, **detail)  # fmt: skip

    def _slice(self, hl: Highlight) -> str:
        if hl.line_end < hl.line_start or hl.line_end - hl.line_start > 40:
            raise ReviewError("E_OFFSET", status=400)
        lines = self.lines
        try:
            texts = [lines[n].text for n in range(hl.line_start, hl.line_end + 1)]
        except KeyError as e:
            raise ReviewError("E_OFFSET", status=400) from e
        if any(lines[n].withheld for n in range(hl.line_start, hl.line_end + 1)):
            raise ReviewError("E_OFFSET", "highlight covers a withheld line", status=400)
        try:
            return " ".join(slice_lines(texts, hl.start_utf16, hl.end_utf16))
        except OffsetError as e:
            raise ReviewError("E_OFFSET", str(e), status=400) from e

    def _rebuild(self, e: ProposedEntry, **changes: Any) -> ProposedEntry:
        ov = self.overrides.get(e.entry_id, {})
        args: dict[str, Any] = {
            "entry_id": e.entry_id, "line_start": e.line_start, "line_end": e.line_end,
            "section": e.section, "lines": self.lines, "reference": self.reference,
            "entry_type": e.entry_type, "employment_type": e.employment_type,
            "title_lines": e.title_lines, "employer_lines": e.employer_lines,
            "date_lines": e.date_lines, "role_category_id": e.role_category_id,
            "origin": e.origin, "edited": True,
            "date_text": ov.get("date_text"), "category_text": ov.get("category_text"),
        }  # fmt: skip
        args.update(changes)
        return build_entry(**args)

    # ---------------------------------------------------------------- actions
    def act(self, entry_id: str, a: EntryAction) -> ProposedEntry:
        self._open()
        e = self._entry(entry_id)
        if a.action == "confirm":
            if e.blocking:
                raise ReviewError("E_CONFIRM_BLOCKED", ",".join(e.blocking), status=409)
            new = e.model_copy(update={"status": EntryStatus.CONFIRMED})
            self._log("confirm", entry=entry_id)
        elif a.action == "reject":
            new = e.model_copy(update={"status": EntryStatus.REJECTED})
            self._log("reject", entry=entry_id)
        elif a.action == "reopen":
            new = e.model_copy(update={"status": EntryStatus.PROPOSED})
            self._log("reopen", entry=entry_id)
        elif a.action == "change_type":
            if a.entry_type is None:
                raise ReviewError("E_BAD_ID", "entry_type missing", status=400)
            new = self._rebuild(e, entry_type=a.entry_type)
            self._log("change_type", entry=entry_id, value=a.entry_type.value)
        elif a.action == "change_employment":
            if a.employment_type is None:
                raise ReviewError("E_BAD_ID", "employment_type missing", status=400)
            new = self._rebuild(e, employment_type=a.employment_type)
            self._log("change_employment", entry=entry_id, value=a.employment_type.value)
        else:  # change_category
            cat = a.role_category_id
            if cat is not None and cat != catalog.NONE and cat not in catalog.by_id():
                raise ReviewError("E_BAD_ID", "unknown category", status=400)
            self.overrides.get(entry_id, {}).pop("category_text", None)
            new = self._rebuild(e, role_category_id=cat, category_text=None)
            self._log("change_category", entry=entry_id, value=cat or catalog.NONE,
                      verified=new.category_verified)  # fmt: skip
        self.entries[entry_id] = new
        return new

    def fix(self, entry_id: str, req: FixRequest) -> ProposedEntry:
        self._open()
        e = self._entry(entry_id)
        hl = req.highlight
        text = self._slice(hl)
        pair: Pair = (hl.line_start, hl.line_end)
        ov = self.overrides.setdefault(entry_id, {})
        if req.field == "whole_entry":
            keep = {
                k: (p if p and hl.line_start <= p[0] and p[1] <= hl.line_end else None)
                for k, p in (("title_lines", e.title_lines), ("employer_lines", e.employer_lines),
                             ("date_lines", e.date_lines))
            }  # fmt: skip
            for key, text_key in (
                ("date_lines", "date_text"),
                ("title_lines", "title_text"),
                ("employer_lines", "employer_text"),
            ):
                if keep[key] is None:
                    ov.pop(text_key, None)
            new = self._rebuild(e, line_start=hl.line_start, line_end=hl.line_end, **keep,
                                date_text=ov.get("date_text"))  # fmt: skip
        else:
            if not (e.line_start <= hl.line_start and hl.line_end <= e.line_end):
                raise ReviewError("E_VERIFY_RANGE", "highlight outside the entry")
            if req.field == "title":
                ov["title_text"] = text  # shown on the slip; verification still reads the lines
                changes: dict[str, Any] = {"title_lines": pair}
                if req.role_category_id is not None:
                    if req.role_category_id not in catalog.by_id():
                        raise ReviewError("E_BAD_ID", "unknown category", status=400)
                    ov["category_text"] = text
                    changes.update(role_category_id=req.role_category_id, category_text=text)
                new = self._rebuild(e, **changes)
            elif req.field == "employer":
                ov["employer_text"] = text
                new = self._rebuild(e, employer_lines=pair)
            else:
                ov["date_text"] = text
                new = self._rebuild(e, date_lines=pair, date_text=text)
        self.entries[entry_id] = new
        self._log("fix", entry=entry_id, field=req.field,
                  hl=[hl.line_start, hl.line_end, hl.start_utf16, hl.end_utf16],
                  pen=req.role_category_id, codes=list(new.error_codes))  # fmt: skip
        return new

    def add(self, req: NewEntryRequest) -> ProposedEntry:
        self._open()
        if len(self.entries) >= MAX_ENTRIES:
            raise ReviewError("E_TOO_MANY", status=409)
        hl = req.highlight
        text = self._slice(hl)
        lines = self.lines
        seg = [lines[n] for n in range(hl.line_start, hl.line_end + 1)]
        section = seg[0].section
        out, _ = RuleExtractor().propose(seg, section)
        entry_id = f"e{len(self.entries) + 1:02d}"
        while entry_id in self.entries:
            entry_id = f"e{int(entry_id[1:]) + 1:02d}"
        new = from_pointers(entry_id=entry_id, line_start=hl.line_start, line_end=hl.line_end,
                            section=section, lines=lines, reference=self.reference, out=out,
                            origin="reviewer")  # fmt: skip
        changes: dict[str, Any] = {"entry_type": req.entry_type}
        if req.role_category_id is not None:
            if req.role_category_id not in catalog.by_id():
                raise ReviewError("E_BAD_ID", "unknown category", status=400)
            self.overrides.setdefault(entry_id, {})["category_text"] = text
            changes.update(role_category_id=req.role_category_id, category_text=text)
        new = self._rebuild(new, **changes)
        overlap = any(
            o.status is not EntryStatus.REJECTED
            and not (o.line_end < new.line_start or new.line_end < o.line_start)
            for o in self.entries.values()
        )
        if overlap:
            new = new.model_copy(update={"warnings": (*new.warnings, "W_OVERLAP")})
        self.entries[entry_id] = new
        self._log("add", entry=entry_id, hl=[hl.line_start, hl.line_end, hl.start_utf16,
                  hl.end_utf16], pen=req.role_category_id, type=req.entry_type.value)  # fmt: skip
        return new

    def acknowledge(self) -> None:
        self._open()
        self.acknowledged_flags = True
        self._log("acknowledge_flags", lines=self.attention_lines())

    # ---------------------------------------------------------------- state
    def attention_lines(self) -> list[int]:
        return [ln.n for ln in self.transcript.lines if ATTENTION_FLAGS & set(ln.flags)]

    def blockers(self) -> list[str]:
        out = []
        undecided = [e.entry_id for e in self.entries.values() if e.status is EntryStatus.PROPOSED]
        if undecided:
            out.append(f"undecided:{len(undecided)}")
        if self.attention_lines() and not self.acknowledged_flags:
            out.append("hidden_text_not_acknowledged")
        if self.sealed is not None:
            out.append("sealed")
        return out

    def stage_table(self) -> list[dict[str, Any]]:
        sm = matrix.stage_months(list(self.entries.values()))
        fits = all_stage_fits(sm)
        out = []
        for ind in tables.industries():
            stages = tables.stages(ind)
            rows = []
            for s in stages:
                per_rule = {f.rule_set: f for f in fits if f.stage_id == s.stage_id}
                rows.append({
                    "stage_id": s.stage_id, "label": s.label_en, "pen": s.pen,
                    "is_default": s.is_default, "months": sm.get(s.stage_id, 0),
                    "status": per_rule["mild-v1"].status.value,
                    "factor_milli": {rs: per_rule[rs].speed_factor_milli for rs in RULE_SETS},
                })  # fmt: skip
            covered = sum(1 for r in rows if r["status"] == "ELIGIBLE")
            default = [r for r in rows if r["is_default"]]
            out.append({
                "industry_id": ind, "label": next(
                    r["label_en"] for r in tables.load("industry") if r["id"] == ind),
                "stages": rows, "eligible": covered, "total": len(rows),
                "default_eligible": sum(1 for r in default if r["status"] == "ELIGIBLE"),
                "default_total": len(default),
            })  # fmt: skip
        return out

    def review_status(self) -> str:
        edited = any(
            e.status is EntryStatus.CONFIRMED and (e.edited or e.origin == "reviewer")
            for e in self.entries.values()
        )
        return "CONFIRMED_WITH_EDIT" if edited else "CONFIRMED_UNEDITED"

    def build_profile(self) -> WorkerInputV1:
        entries = list(self.entries.values())
        sm = matrix.stage_months(entries)
        profile = WorkerInputV1(
            worker_id=f"wrk_{self.cv_sha256[:8]}",
            review_status=self.review_status(),
            matrix=matrix.build(entries, self.lines, self.reference),
            stage_fits=all_stage_fits(sm),
            seal=SealInfo(
                cv_sha256=self.cv_sha256, model_tag=self.extractor.model_tag,
                model_digest=self.extractor.model_digest,
                prompt_version=self.extractor.prompt_version,
                ollama_options=dict(self.extractor.options), embedding_model="none",
                esco_version="none", taxonomy_db_sha256=catalog.tables_sha256(),
                schema_version="WorkerInputV1", reference_date=self.reference_date,
                confirmation_log_sha256=sha256_canonical(self.confirmation_log),
            ),
        )  # fmt: skip
        return profile

    def seal(self, workspace: Path) -> WorkerInputV1:
        self._open()
        blockers = self.blockers()
        if blockers:
            raise ReviewError("E_NOT_READY", ",".join(blockers), status=409)
        profile = self.build_profile()
        digest = profile_hash(profile)
        self.audit.append("profile.sealed", actor="reviewer", cv_id=self.cv_id,
                          worker_id=profile.worker_id, sha256=digest,
                          review_status=profile.review_status)  # fmt: skip
        sealed = profile.model_copy(update={
            "profile_sha256": digest, "sealed_at": self.audit.records[-1]["ts"],
            "audit_ref": f"audit.jsonl#{self.audit.records[-1]['seq']}",
        })  # fmt: skip
        (workspace / "profile.json").write_text(sealed.model_dump_json(indent=2), encoding="utf-8")
        self.sealed = sealed
        return sealed

    def entry_view(self, e: ProposedEntry) -> dict[str, Any]:
        lines = self.lines
        ov = self.overrides.get(e.entry_id, {})
        cat = catalog.by_id().get(e.role_category_id or "")
        return {
            **e.model_dump(mode="json"),
            "blocking": list(e.blocking),
            "title_text": ov.get("title_text") or cited_text(lines, e.title_lines),
            "employer_text": ov.get("employer_text") or cited_text(lines, e.employer_lines),
            "date_text": ov.get("date_text") or cited_text(lines, e.date_lines),
            "category_label": cat.label_en if cat else None,
            "category_pen": cat.pen if cat else None,
        }

    def view(self) -> dict[str, Any]:
        entries = list(self.entries.values())
        return {
            "cv_id": self.cv_id,
            "workspace_id": self.workspace_id,
            "reference_date": self.reference_date.isoformat(),
            "extractor": {"name": self.extractor.name, "model_tag": self.extractor.model_tag,
                          "prompt_version": self.extractor.prompt_version,
                          "cache_hit": self.cache_hit},  # fmt: skip
            "transcript": {
                "source": self.transcript.source, "word_count": self.transcript.word_count,
                "lines": [ln.model_dump(mode="json") for ln in self.transcript.lines],
            },
            "entries": [self.entry_view(e) for e in entries],
            "matrix": matrix.build(entries, self.lines, self.reference).model_dump(mode="json"),
            "stages": self.stage_table(),
            "attention_lines": self.attention_lines(),
            "acknowledged": self.acknowledged_flags,
            "blockers": self.blockers(),
            "review_status": self.review_status(),
            "sealed": None if self.sealed is None else {
                "worker_id": self.sealed.worker_id, "sha256": self.sealed.profile_sha256,
                "sealed_at": self.sealed.sealed_at,
            },
        }  # fmt: skip


def profile_hash(p: WorkerInputV1) -> str:
    body = p.model_dump(mode="json", exclude={"profile_sha256", "sealed_at", "audit_ref"})
    return sha256_canonical(body)
