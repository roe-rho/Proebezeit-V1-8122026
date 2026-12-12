"""Shared fixtures for the CV intake tests: made-up sample CVs only, fixed clock and date."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from proebezeit.intake import pipeline
from proebezeit.intake.audit import AuditLog
from proebezeit.intake.extractors import RuleExtractor
from proebezeit.intake.review import ExtractorInfo, ReviewSession
from proebezeit.intake.samples import DIR as SAMPLES

REFERENCE = date(2026, 11, 30)


def fixed_clock() -> datetime:
    return datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


@pytest.fixture
def samples() -> Path:
    return SAMPLES


@pytest.fixture
def make_session(tmp_path: Path) -> Callable[[str], ReviewSession]:
    counter: list[int] = []

    def make(name: str) -> ReviewSession:
        data = (SAMPLES / name).read_bytes()
        ex = RuleExtractor()
        res = pipeline.extract(data, name, ex, REFERENCE)
        counter.append(1)
        ws = tmp_path / f"{name.replace('.', '_')}_{len(counter)}"
        ws.mkdir()
        return ReviewSession(
            cv_id="00000000-0000-4000-8000-000000000001",
            workspace_id="ws_test",
            cv_sha256=res.cv_sha256,
            reference_date=REFERENCE,
            transcript=res.transcript,
            entries={e.entry_id: e for e in res.entries},
            extractor=ExtractorInfo(
                ex.name, ex.model_tag, ex.model_digest, ex.prompt_version, dict(ex.options)
            ),
            audit=AuditLog(ws / "audit.jsonl", clock=fixed_clock),
        )

    return make
