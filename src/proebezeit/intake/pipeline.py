"""Public API of the intake: bytes -> transcript -> proposed entries (docs/05 "intake.pipeline").

Gate -> text (PDF layer, OCR or plain text) -> normalise + flags -> sections -> segments ->
one extractor call per segment -> Python verification. The file bytes stay in RAM and are dropped
after reading (S4); the cache keeps proposals only.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from proebezeit.data.hashing import sha256_bytes
from proebezeit.intake import catalog, gate, normalize, ocr, segmenter, text_pdf
from proebezeit.intake.cache import ProposalCache, cache_key
from proebezeit.intake.extractors import CallStats, Extractor, ExtractorError, RuleExtractor
from proebezeit.intake.verifier import from_pointers
from proebezeit.models.intake import ProposedEntry, Transcript

Progress = Callable[[str, int, int], None]  # (stage, done, total)
FATAL = frozenset({"E_MODEL_DOWN", "E_MODEL_DIGEST", "E_BUSY"})  # stop the whole CV


def _quiet(stage: str, done: int, total: int) -> None:
    return None


@dataclass
class Extraction:
    cv_sha256: str
    transcript: Transcript
    entries: tuple[ProposedEntry, ...]
    cache_hit: bool
    calls: list[CallStats] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)  # (entry_id, error code)


def read(data: bytes, filename: str) -> tuple[str, Transcript]:
    """(sha256 of the bytes, transcript with sections). Raises ``GateError``."""
    g = gate.check(data, filename)
    if g.kind == "pdf":
        raw = text_pdf.extract(data)
        src = [normalize.SourceLine(r.page, r.text, r.flags, r.gap_before) for r in raw]
        kind: Literal["pdf", "text", "ocr"] = "pdf"
    elif g.kind == "text":
        src = normalize.from_text(data.decode("utf-8-sig"))
        kind = "text"
    else:
        src = normalize.from_text(ocr.image_to_text(data))
        kind = "ocr"
    t = segmenter.assign_sections(normalize.build(src, kind))
    return sha256_bytes(data), t


def propose(
    t: Transcript,
    extractor: Extractor,
    reference: date,
    progress: Progress = _quiet,
    fallback: bool = True,
) -> tuple[tuple[ProposedEntry, ...], list[CallStats], list[tuple[str, str]]]:
    """One extractor call per segment. With ``fallback`` an entry whose model answer is invalid,
    cut off or timed out is proposed by the rules and marked (D20); without it the entry is left out
    and the failure reported (evaluation runs)."""
    lines = {ln.n: ln for ln in t.lines}
    segs = segmenter.segment(t)
    ref = (reference.year, reference.month)
    rules = RuleExtractor()
    out: list[ProposedEntry] = []
    calls: list[CallStats] = []
    failures: list[tuple[str, str]] = []
    for i, seg in enumerate(segs, start=1):
        progress("ai" if extractor.name != "rules" else "rules", i - 1, len(segs))
        entry_id = f"e{i:02d}"
        seg_lines = [lines[n] for n in range(seg.line_start, seg.line_end + 1)]
        origin: Literal["model", "rules"] = "model" if extractor.name != "rules" else "rules"
        try:
            ptr, stats = extractor.propose(seg_lines, seg.section)
        except ExtractorError as e:
            if e.code in FATAL:
                raise
            failures.append((entry_id, e.code))
            if not fallback:
                continue
            ptr, stats = rules.propose(seg_lines, seg.section)
            origin = "rules"
        if stats is not None:
            calls.append(stats)
        entry = from_pointers(entry_id=entry_id, line_start=seg.line_start, line_end=seg.line_end,
                              section=seg.section, lines=lines, reference=ref, out=ptr,
                              origin=origin)  # fmt: skip
        if origin == "rules" and extractor.name != "rules":
            code = next(c for eid, c in failures if eid == entry_id)
            entry = entry.model_copy(update={"warnings": (*entry.warnings, f"W_AI_FAILED:{code}")})
        out.append(entry)
    progress("verify", len(segs), len(segs))
    return tuple(out), calls, failures


def extract(
    data: bytes,
    filename: str,
    extractor: Extractor,
    reference: date,
    cache: ProposalCache | None = None,
    progress: Progress = _quiet,
    fallback: bool = True,
) -> Extraction:
    progress("gate", 0, 1)
    cv_sha, t = read(data, filename)
    progress("text", 1, 1)
    key = None
    if cache is not None:
        key = cache_key(cv_sha, catalog.tables_sha256(), extractor.model_digest,
                        extractor.prompt_version, reference)  # fmt: skip
        hit = cache.get(key)
        if hit is not None:
            progress("cache", 1, 1)
            return Extraction(cv_sha, t, hit, cache_hit=True)
    entries, calls, failures = propose(t, extractor, reference, progress, fallback)
    if cache is not None and key is not None and not failures:
        cache.put(key, entries)
    return Extraction(cv_sha, t, entries, False, calls, failures)
