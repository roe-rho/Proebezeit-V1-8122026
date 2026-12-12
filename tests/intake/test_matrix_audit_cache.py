"""Profile matrix arithmetic, audit hash chain, proposal cache, and the loopback-only model client."""

from __future__ import annotations

import socket
import urllib.request
from collections.abc import Callable
from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from proebezeit.intake import extractors, matrix
from proebezeit.intake.audit import AuditLog, verify_chain
from proebezeit.intake.cache import ProposalCache, cache_key
from proebezeit.intake.review import ReviewSession
from proebezeit.models.intake import EntryAction, EntryStatus

from .conftest import fixed_clock


def test_hhi_rounding() -> None:
    assert matrix.hhi_ppm([]) == 0
    assert matrix.hhi_ppm([12]) == 1_000_000
    assert matrix.hhi_ppm([1, 1]) == 500_000
    exact = Fraction(1, 3) ** 2 * 3 * 1_000_000  # 333333.33...
    assert matrix.hhi_ppm([5, 5, 5]) == 333_333 == int(exact + Fraction(1, 2))
    # 69, 30, 12 months: sum of squared shares, computed exactly
    want = (Fraction(69, 111) ** 2 + Fraction(30, 111) ** 2 + Fraction(12, 111) ** 2) * 10**6
    assert matrix.hhi_ppm([69, 30, 12]) == int(want + Fraction(1, 2))


def test_matrix_from_confirmed_jobs(make_session: Callable[[str], ReviewSession]) -> None:
    s = make_session("sample_de.txt")
    for eid in list(s.entries):
        s.act(eid, EntryAction(action="confirm"))
    m = matrix.build(list(s.entries.values()), s.lines, s.reference)
    occ = {k: (v.months, v.recency_months, v.evidence_level) for k, v in m.occupations.items()}
    assert occ["rc_backend_dev"] == (69, 0, 2)  # ongoing to 11/2026
    assert occ["rc_qa_tester"][0] == 30
    assert occ["rc_qa_tester"][1] == 69  # 02/2021 -> 11/2026
    assert occ["rc_qa_tester"][2] == 3  # degree line names software testing
    assert occ["rc_it_support"][0] == 12
    assert m.variety_count == 3
    assert any(u.startswith("skills_list:") for u in m.unverified)


def test_overlapping_jobs_are_not_double_counted(
    make_session: Callable[[str], ReviewSession],
) -> None:
    s = make_session("sample_de.txt")
    qa = next(e for e in s.entries.values() if e.role_category_id == "rc_qa_tester")
    twin = qa.model_copy(update={"entry_id": "e90", "status": EntryStatus.CONFIRMED})
    entries = [qa.model_copy(update={"status": EntryStatus.CONFIRMED}), twin]
    assert len(matrix.category_months(entries)["rc_qa_tester"]) == 30  # union, not 60


def test_audit_chain_detects_tampering(tmp_path: Path) -> None:
    log = AuditLog(tmp_path / "audit.jsonl", clock=fixed_clock)
    log.append("cv.uploaded", lines=20)
    log.append("entry.confirm", actor="reviewer", entry="e01")
    assert verify_chain(log.records)
    reread = AuditLog(tmp_path / "audit.jsonl")
    assert reread.records == log.records and verify_chain(reread.records)
    tampered = [dict(r) for r in log.records]
    tampered[0]["detail"] = {"lines": 21}
    assert not verify_chain(tampered)
    assert not verify_chain(log.records[1:])  # a removed record breaks the chain


def test_audit_refuses_free_text(tmp_path: Path) -> None:
    log = AuditLog(tmp_path / "audit.jsonl", clock=fixed_clock)
    with pytest.raises(ValueError):
        log.append("note", text="x" * 81)
    with pytest.raises(ValueError):
        log.append("note", nested={"a": ["y" * 200]})


def test_cache_key_and_damage(tmp_path: Path) -> None:
    args = ("a" * 64, "b" * 64, "digest", "pointer_v1", date(2026, 11, 30))
    k = cache_key(*args)
    assert k == cache_key(*args)
    assert k != cache_key(*args[:4], date(2026, 12, 31))  # reference date is part of the key
    assert k != cache_key(args[0], args[1], "other", args[3], args[4])
    c = ProposalCache(tmp_path)
    assert c.get(k) is None
    (tmp_path / f"{k}.json").write_text("not json", "utf-8")
    assert c.get(k) is None  # damaged file ignored, not trusted
    with pytest.raises(ValueError):
        c.get("../../etc/passwd")


def test_model_url_is_loopback_and_proxy_free() -> None:
    assert extractors.OLLAMA_URL == "http://127.0.0.1:11434"
    # build_opener(ProxyHandler({})) replaces the default, environment-reading proxy handler
    assert not any(isinstance(h, urllib.request.ProxyHandler) and h.proxies
                   for h in extractors._OPENER.handlers)  # fmt: skip


def test_model_client_only_connects_to_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv("http_proxy", "http://proxy.example:3128")
    seen: list[Any] = []

    def fake_connect(self: socket.socket, address: Any) -> None:
        seen.append(address)
        raise ConnectionRefusedError

    monkeypatch.setattr(socket.socket, "connect", fake_connect)
    status = extractors.model_status()
    assert status["ollama_up"] is False
    assert seen and all(addr[0] in ("127.0.0.1", "::1") for addr in seen)


def test_options_are_deterministic() -> None:
    o = extractors.OPTIONS
    assert o["temperature"] == 0 and o["top_k"] == 1 and o["seed"] == 42
    assert all(isinstance(v, int | bool) for v in o.values())  # float-free for the seal hash
