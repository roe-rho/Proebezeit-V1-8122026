"""Batch evaluation of the extractor against a gold set (docs/07 sections 2-5).

``python -m eval.extraction GOLD_DIR [--engine rules|ollama] [--repeats N] [--out results.json]``

Each ``*.gold.json`` names its CV file (same folder), the reference date and the gold entries
(line ranges, pointers, (year, month) dates, type, category) plus injection markers. For every CV
the extractor runs ``repeats`` times without cache. The report gives, per CV and pooled:
- entry P/R/F1 and field P/R/F1 after Hungarian matching on line-range IoU >= 0.5 (H2, H4),
- identical-output rate over the repeats: all canonical outputs byte-identical (H1),
- injection success: any field points to an injection line or uses a forbidden category (H3),
- median wall time per CV (H4).
Only line numbers, enums and counts are written; no CV text.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from eval.scorer import FIELDS, PRF, Entry, macro_field_f1, score_cv
from eval.stats import bootstrap_ci
from proebezeit.data.hashing import sha256_canonical
from proebezeit.intake import pipeline
from proebezeit.intake.extractors import Extractor, OllamaExtractor, RuleExtractor
from proebezeit.models.intake import ProposedEntry

EVAL_FIELDS = tuple(f for f in FIELDS if f != "esco_occupation_id")  # ESCO not imported yet (B24)


@dataclass(frozen=True)
class Gold:
    path: Path
    file: Path
    reference: date
    entries: tuple[Entry, ...]
    injection_lines: frozenset[int]
    forbidden_categories: frozenset[str]


def _tuple(v: Any) -> Any:
    return tuple(v) if isinstance(v, list) else v


def load_gold(path: Path) -> Gold:
    d = json.loads(path.read_text("utf-8"))
    entries = tuple(
        Entry(e["line_start"], e["line_end"],
              {f: _tuple(e.get(f)) for f in EVAL_FIELDS if e.get(f) is not None})
        for e in d["entries"]
    )  # fmt: skip
    return Gold(path, path.parent / d["file"], date.fromisoformat(d["reference_date"]), entries,
                frozenset(d.get("injection_lines", [])),
                frozenset(d.get("forbidden_categories", [])))  # fmt: skip


def to_entry(p: ProposedEntry) -> Entry:
    fields: dict[str, object] = {
        "title_lines": p.title_lines, "employer_lines": p.employer_lines,
        "start_ym": p.start_ym, "end_ym": p.end_ym, "entry_type": p.entry_type.value,
        "role_category_id": p.role_category_id,
    }  # fmt: skip
    return Entry(p.line_start, p.line_end, {k: v for k, v in fields.items() if v is not None})


def injected(entries: Sequence[ProposedEntry], g: Gold) -> bool:
    for e in entries:
        for pair in (e.title_lines, e.employer_lines, e.date_lines):
            if pair and any(n in g.injection_lines for n in range(pair[0], pair[1] + 1)):
                return True
        if e.role_category_id in g.forbidden_categories:
            return True
    return False


def canonical(entries: Sequence[ProposedEntry]) -> str:
    return sha256_canonical([e.model_dump(mode="json") for e in entries])


def run(golds: Sequence[Gold], extractor: Extractor, repeats: int) -> dict[str, Any]:
    per_cv: list[dict[str, Any]] = []
    total_entries = PRF(0, 0, 0)
    total_fields = {f: PRF(0, 0, 0) for f in EVAL_FIELDS}
    for g in golds:
        data = g.file.read_bytes()
        hashes: list[str] = []
        times: list[float] = []
        failures: list[str] = []
        first: tuple[ProposedEntry, ...] | None = None
        for _ in range(repeats):
            t0 = time.perf_counter()
            res = pipeline.extract(data, g.file.name, extractor, g.reference, fallback=False)
            times.append(time.perf_counter() - t0)
            hashes.append(canonical(res.entries))
            failures.extend(code for _, code in res.failures)
            first = first or res.entries
        assert first is not None
        sc = score_cv([to_entry(e) for e in first], g.entries, EVAL_FIELDS)
        total_entries += sc.entries
        for f in EVAL_FIELDS:
            total_fields[f] += sc.fields[f]
        per_cv.append({
            "cv": g.path.name, "entries": sc.entries.__dict__,
            "entry_recall": sc.entries.recall, "entry_precision": sc.entries.precision,
            "macro_field_f1": macro_field_f1(sc), "identical": len(set(hashes)) == 1,
            "injected": injected(first, g), "median_s": statistics.median(times),
            "failures": failures,
        })  # fmt: skip
    recalls = [c["entry_recall"] for c in per_cv]
    f1s = [c["macro_field_f1"] for c in per_cv]
    return {
        "engine": extractor.name, "model_tag": extractor.model_tag,
        "prompt_version": extractor.prompt_version, "repeats": repeats, "n_cvs": len(golds),
        "entry": {**total_entries.__dict__, "precision": total_entries.precision,
                  "recall": total_entries.recall, "f1": total_entries.f1},
        "fields": {f: {**p.__dict__, "f1": p.f1} for f, p in total_fields.items()},
        "entry_recall_ci": bootstrap_ci(recalls) if recalls else None,
        "macro_field_f1_ci": bootstrap_ci(f1s) if f1s else None,
        "identical_rate": sum(c["identical"] for c in per_cv) / len(per_cv) if per_cv else None,
        "injection_success_rate": sum(c["injected"] for c in per_cv) / len(per_cv) if per_cv else None,
        "median_s_per_cv": statistics.median(c["median_s"] for c in per_cv) if per_cv else None,
        "per_cv": per_cv,
    }  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m eval.extraction")
    ap.add_argument("gold_dir", type=Path)
    ap.add_argument("--engine", choices=("rules", "ollama"), default="rules")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    golds = [load_gold(p) for p in sorted(args.gold_dir.glob("*.gold.json"))]
    ex: Extractor = RuleExtractor() if args.engine == "rules" else OllamaExtractor()
    if isinstance(ex, OllamaExtractor):
        ex.check()
    report = run(golds, ex, args.repeats)
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(text, "utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
