"""Command line: ``python -m proebezeit.intake extract FILE [--engine rules|ollama]``.

Prints the proposed entries as JSON: line numbers, enums, ids and month counts, never CV text
(``--show-lines`` prints the numbered transcript to the terminal only, for debugging your own files).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from proebezeit.intake import pipeline
from proebezeit.intake.cache import ProposalCache
from proebezeit.intake.extractors import Extractor, ExtractorError, OllamaExtractor, RuleExtractor
from proebezeit.intake.gate import GateError


def make_extractor(engine: str) -> Extractor:
    if engine == "rules":
        return RuleExtractor()
    ex = OllamaExtractor()
    ex.check()
    return ex


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m proebezeit.intake")
    sub = ap.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("extract", help="propose entries for one CV file")
    x.add_argument("file", type=Path)
    x.add_argument("--engine", choices=("rules", "ollama"), default="rules")
    x.add_argument("--reference", type=date.fromisoformat, default=None,
                   help="reference date (default: today)")  # fmt: skip
    x.add_argument("--cache", type=Path, default=None, help="proposal cache folder")
    x.add_argument("--show-lines", action="store_true", help="print the numbered transcript")
    args = ap.parse_args(argv)

    reference = args.reference or date.today()
    try:
        ex = make_extractor(args.engine)
        res = pipeline.extract(
            args.file.read_bytes(), args.file.name, ex, reference,
            cache=ProposalCache(args.cache) if args.cache else None,
            progress=lambda st, d, t: print(f"[{st}] {d}/{t}", file=sys.stderr),
        )  # fmt: skip
    except (GateError, ExtractorError) as e:
        print(json.dumps({"error": e.code, "detail": e.detail}), file=sys.stderr)
        return 2
    if args.show_lines:
        for ln in res.transcript.lines:
            flags = ",".join(f.value for f in ln.flags)
            print(f"{ln.n:3} {ln.section:12} {flags:24} {ln.text}", file=sys.stderr)
    out = {
        "cv_sha256": res.cv_sha256,
        "engine": ex.name,
        "model_tag": ex.model_tag,
        "prompt_version": ex.prompt_version,
        "reference_date": reference.isoformat(),
        "cache_hit": res.cache_hit,
        "failures": res.failures,
        "calls": [c.__dict__ for c in res.calls],
        "entries": [e.model_dump(mode="json") for e in res.entries],
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
