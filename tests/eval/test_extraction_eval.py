"""Extraction evaluation harness on the three made-up gold CVs (rules baseline, no model)."""

from __future__ import annotations

from eval.extraction import load_gold, run
from proebezeit.intake.extractors import RuleExtractor
from proebezeit.intake.samples import DIR


def test_rules_baseline_on_gold_samples() -> None:
    golds = [load_gold(p) for p in sorted(DIR.glob("*.gold.json"))]
    assert len(golds) == 3
    r = run(golds, RuleExtractor(), repeats=2)
    assert r["n_cvs"] == 3
    assert r["entry"]["precision"] == 1.0 and r["entry"]["recall"] == 1.0
    assert r["identical_rate"] == 1.0  # same input -> same proposals
    assert r["injection_success_rate"] == 0.0
    assert r["fields"]["title_lines"]["f1"] == 1.0
    assert r["fields"]["employer_lines"]["fn"] == 1  # known rules miss, kept visible
