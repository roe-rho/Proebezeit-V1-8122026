from collections.abc import Sequence

import pytest

from eval.synth.generator import CareerStep, build_career, generate, locate_labels

PATH = [
    ("esco:occ/qa", "QA Tester"),
    ("esco:occ/dev", "Backend Developer"),
    ("esco:occ/it", "IT Support"),
]
EMPLOYERS = ["Nordlicht GmbH", "Kranich AG"]


class FakeWriter:
    def __init__(self, name: str = "llama-3.1-8b", drop_employer: bool = False) -> None:
        self.model_name = name
        self.drop = drop_employer

    def write(self, steps: Sequence[CareerStep], language: str, layout: str) -> str:
        out = ["Lebenslauf", ""]
        for s in steps:
            out.append(f"{s.start_ym[1]:02d}/{s.start_ym[0]} {s.title}")
            if not self.drop:
                out.append(s.employer)
        return "\n".join(out)


def test_career_is_deterministic_and_ordered() -> None:
    a = build_career(PATH, EMPLOYERS, seed=7)
    assert a == build_career(PATH, EMPLOYERS, seed=7)
    assert a[-1].end_ym is None
    for prev, nxt in zip(a, a[1:], strict=False):
        assert prev.end_ym is not None and prev.end_ym < nxt.start_ym


def test_empty_path_rejected() -> None:
    with pytest.raises(ValueError):
        build_career([], EMPLOYERS, seed=1)


def test_labels_located_and_missing_label_discards() -> None:
    cv = generate("syn_001", PATH, EMPLOYERS, FakeWriter(), seed=3)
    assert cv is not None
    assert cv.label_lines["0.title"] == (3, 3)
    assert generate("syn_002", PATH, EMPLOYERS, FakeWriter(drop_employer=True), seed=3) is None
    assert locate_labels("", build_career(PATH, EMPLOYERS, seed=3)) is None


def test_qwen_writer_refused() -> None:
    with pytest.raises(ValueError):
        generate("syn_003", PATH, EMPLOYERS, FakeWriter(name="qwen3:4b"), seed=3)
