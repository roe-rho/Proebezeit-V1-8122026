"""Extractors turn one segmented entry into ``PointerOutput`` (line pointers + enums, no text).

- ``RuleExtractor``: deterministic rules, no model. Offline fallback, test double and the
  "rules only" comparison arm.
- ``OllamaExtractor``: the local model (Qwen3-4B-Instruct-2507, Q4_K_M) behind Ollama on 127.0.0.1,
  one call per entry, output constrained by a JSON schema built for that entry (B22): every line
  pointer is an enum of the entry's visible line numbers plus 0, categories an enum of the table ids.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import resources
from typing import Any, Protocol

from pydantic import ValidationError

from proebezeit.intake import catalog
from proebezeit.intake.dates import has_date, non_date_words
from proebezeit.models.intake import EmploymentType, EntryType, Line, PointerOutput, Section

OLLAMA_URL = "http://127.0.0.1:11434"  # hard-coded loopback (DECISION_LOG S1); never configurable
MODEL_TAG = "qwen3:4b-instruct-2507-q4_K_M"
MODEL_DIGEST = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
PROMPT_VERSION = "pointer_v1"
# Integers and booleans only, so the options can go into the canonical (float-free) seal JSON.
OPTIONS: dict[str, int | bool] = {
    "temperature": 0, "top_k": 1, "seed": 42, "num_thread": 4, "num_ctx": 8192, "num_predict": 512,
}  # fmt: skip
TIMEOUT_S = 600


class ExtractorError(RuntimeError):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class CallStats:
    """What the audit log may keep about one model call: no text, only counts and codes."""

    duration_ms: int
    prompt_tokens: int
    output_tokens: int
    done_reason: str


class Extractor(Protocol):
    name: str
    model_tag: str
    model_digest: str
    prompt_version: str
    options: dict[str, int | bool]

    def propose(
        self, lines: Sequence[Line], section: Section
    ) -> tuple[PointerOutput, CallStats | None]: ...


SECTION_TYPE: dict[str, EntryType] = {
    "experience": EntryType.JOB,
    "education": EntryType.EDUCATION,
    "certificates": EntryType.CERTIFICATE,
    "projects": EntryType.PROJECT,
    "skills": EntryType.SKILLS_LIST,
    "languages": EntryType.SKILLS_LIST,
}
_EMPLOYMENT = (
    (EmploymentType.INTERNSHIP, r"praktikum|praktikant|intern(?:ship)?|werkstudent"),
    (EmploymentType.APPRENTICESHIP, r"ausbildung|azubi|auszubildende|apprentice(?:ship)?"),
    (EmploymentType.PART_TIME, r"teilzeit|part[- ]time|minijob|nebenjob"),
    (
        EmploymentType.FREELANCE,
        r"freiberuf\w*|freelance\w*|selbstständig|selbständig|self-employed",
    ),
    (EmploymentType.FULL_TIME, r"vollzeit|full[- ]time"),
)
_BULLET = re.compile(r"^\s*(?:[-–—•·*▪◦►✓]|\d{1,2}[.)])\s+")
_ORG = re.compile(
    r"\b(?:gmbh|ag|kg|se|ug|e\.v\.|inc\.?|ltd\.?|llc|corp\.?|co\.|universit\w*|hochschule|schule|"
    r"school|college|institut\w*|akademie|academy|ihk|bank|group|gruppe|klinikum|stadt|verlag)\b",
    re.I,
)


def _pair(n: int | None) -> tuple[int, int]:
    return (0, 0) if n is None else (n, n)


class RuleExtractor:
    """Pointers from layout rules. Same output type as the model, so the pipeline cannot tell them
    apart except by ``name``."""

    name = "rules"
    model_tag = "rules"
    model_digest = "rules-v1"
    prompt_version = "rules_v1"
    options: dict[str, int | bool] = {}

    def propose(
        self, lines: Sequence[Line], section: Section
    ) -> tuple[PointerOutput, CallStats | None]:
        visible = [ln for ln in lines if not ln.withheld]
        date_line: int | None = next((ln.n for ln in visible if has_date(ln.text)), None)
        plain = [ln for ln in visible if non_date_words(ln.text) and not _BULLET.match(ln.text)]
        named = [ln for ln in plain if not _ORG.search(ln.text)]
        title_ln: Line | None = (named or plain or [None])[0]  # type: ignore[list-item]
        title: int | None = title_ln.n if title_ln is not None else None
        org_ln = next((ln for ln in plain if _ORG.search(ln.text) and ln.n != title), None)
        if org_ln is None and title_ln is not None and _ORG.search(title_ln.text):
            org_ln = title_ln  # "Senior QA Engineer, Example Retail Ltd"
        if org_ln is None:
            org_ln = next((ln for ln in plain if title is not None and ln.n == title + 1), None)
        org: int | None = org_ln.n if org_ln is not None else None
        joined = " ".join(ln.text for ln in visible)
        emp = next(
            (et for et, pat in _EMPLOYMENT if re.search(rf"(?<!\w)(?:{pat})(?!\w)", joined, re.I)),
            EmploymentType.UNKNOWN,
        )
        etype = SECTION_TYPE.get(section, EntryType.OTHER)
        if etype is EntryType.EDUCATION and emp is EmploymentType.INTERNSHIP:
            etype = EntryType.JOB
        if etype is EntryType.EDUCATION and emp is EmploymentType.APPRENTICESHIP:
            etype = EntryType.JOB
        title_text = title_ln.text if title_ln is not None else ""
        cat = catalog.best_category(title_text) or catalog.NONE
        if etype is EntryType.SKILLS_LIST:  # a list of skills is not a role and has no pointers
            title, org, date_line, cat = None, None, None, catalog.NONE
        out = PointerOutput(
            title_lines=_pair(title), employer_lines=_pair(org), date_lines=_pair(date_line),
            entry_type=etype, employment_type=emp, role_category_id=cat,
        )  # fmt: skip
        return out, None


def entry_schema(line_numbers: Sequence[int]) -> dict[str, Any]:
    """JSON schema for one entry: pointers can only name visible lines of this entry (or 0)."""
    nums = sorted({0, *line_numbers})
    pair = {
        "type": "array",
        "items": {"type": "integer", "enum": nums},
        "minItems": 2,
        "maxItems": 2,
    }
    cats = [catalog.NONE, *(c.id for c in catalog.categories())]
    return {
        "type": "object",
        "properties": {
            "title_lines": pair,
            "employer_lines": pair,
            "date_lines": pair,
            "entry_type": {"type": "string", "enum": [e.value for e in EntryType]},
            "employment_type": {"type": "string", "enum": [e.value for e in EmploymentType]},
            "role_category_id": {"type": "string", "enum": cats},
        },
        "required": [
            "title_lines",
            "employer_lines",
            "date_lines",
            "entry_type",
            "employment_type",
            "role_category_id",
        ],  # fmt: skip
        "additionalProperties": False,
    }


def render_lines(lines: Sequence[Line]) -> str:
    rows = []
    for ln in lines:
        text = "[withheld]" if ln.withheld else ln.text.replace("<", "‹").replace(">", "›")
        rows.append(f"L{ln.n}: {text}")
    return "\n".join(rows)


def render_categories() -> str:
    return "\n".join(f"{c.id}: {c.label_en} / {c.label_de}" for c in catalog.categories())


def prompt_text(version: str = PROMPT_VERSION) -> str:
    return (
        resources.files("proebezeit.intake.prompts").joinpath(f"{version}.txt").read_text("utf-8")
    )


# No proxy handler: a proxy set in the environment (HTTP_PROXY) must never see CV text (B26).
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_LOCK = threading.Lock()  # one inference at a time (docs/02 B1 "AI client")


def _post(path: str, body: dict[str, Any], timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(  # noqa: S310 - fixed http://127.0.0.1 URL
        OLLAMA_URL + path, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )  # fmt: skip
    with _OPENER.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))  # type: ignore[no-any-return]


def _get(path: str, timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(OLLAMA_URL + path, method="GET")  # noqa: S310 - loopback only
    with _OPENER.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))  # type: ignore[no-any-return]


def model_status() -> dict[str, Any]:
    """Is Ollama up, and is the pinned model present with the pinned digest? (G12)"""
    try:
        tags = _get("/api/tags", timeout=2)
    except (urllib.error.URLError, OSError, ValueError):
        return {"ollama_up": False, "model_ok": False, "digest_ok": False, "tag": MODEL_TAG}
    found = next((m for m in tags.get("models", []) if m.get("name") == MODEL_TAG), None)
    return {
        "ollama_up": True,
        "model_ok": found is not None,
        "digest_ok": found is not None and found.get("digest") == MODEL_DIGEST,
        "tag": MODEL_TAG,
    }


class OllamaExtractor:
    name = "ollama"
    model_tag = MODEL_TAG
    model_digest = MODEL_DIGEST
    prompt_version = PROMPT_VERSION
    options = OPTIONS

    def __init__(self, keep_alive: int | str = 0) -> None:
        self.keep_alive = keep_alive
        self.system = prompt_text()

    def check(self) -> None:
        st = model_status()
        if not st["ollama_up"] or not st["model_ok"]:
            raise ExtractorError("E_MODEL_DOWN")
        if not st["digest_ok"]:
            raise ExtractorError("E_MODEL_DIGEST")

    def messages(self, lines: Sequence[Line], section: Section) -> list[dict[str, str]]:
        user = (
            f"<section>{section}</section>\n<categories>\n{render_categories()}\n</categories>\n"
            f"<cv_lines>\n{render_lines(lines)}\n</cv_lines>"
        )
        return [{"role": "system", "content": self.system}, {"role": "user", "content": user}]

    def propose(
        self, lines: Sequence[Line], section: Section
    ) -> tuple[PointerOutput, CallStats | None]:
        visible = [ln.n for ln in lines if not ln.withheld]
        body = {
            "model": MODEL_TAG, "messages": self.messages(lines, section), "stream": False,
            "format": entry_schema(visible), "think": False, "options": OPTIONS,
            "keep_alive": self.keep_alive,
        }  # fmt: skip
        if not _LOCK.acquire(timeout=TIMEOUT_S):
            raise ExtractorError("E_BUSY")
        t0 = time.perf_counter()
        try:
            data = _post("/api/chat", body, TIMEOUT_S)
        except TimeoutError as e:
            raise ExtractorError("E_AI_TIMEOUT") from e
        except (urllib.error.URLError, OSError) as e:
            raise ExtractorError("E_MODEL_DOWN") from e
        finally:
            _LOCK.release()
        stats = CallStats(
            duration_ms=int((time.perf_counter() - t0) * 1000),
            prompt_tokens=int(data.get("prompt_eval_count", 0)),
            output_tokens=int(data.get("eval_count", 0)),
            done_reason=str(data.get("done_reason", "")),
        )
        if stats.done_reason == "length":
            raise ExtractorError("E_AI_TRUNCATED")
        content = data.get("message", {}).get("content", "")
        try:
            raw = json.loads(content)
            raw = {k: tuple(v) if isinstance(v, list) else v for k, v in raw.items()}
            return PointerOutput.model_validate(raw), stats
        except (ValueError, ValidationError, AttributeError) as e:
            raise ExtractorError("E_AI_SCHEMA") from e
