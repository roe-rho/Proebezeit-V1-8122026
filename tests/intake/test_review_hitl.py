"""Human-in-the-loop rules (docs/04 §3-4, B27): nothing counts until a person decides, an edit
always goes back to "to decide", errors block confirmation, hidden text must be acknowledged,
and the seal is reproducible."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from proebezeit.intake.audit import verify_chain
from proebezeit.intake.review import ReviewError, ReviewSession, profile_hash
from proebezeit.models.intake import (
    EntryAction,
    EntryStatus,
    EntryType,
    FixRequest,
    Highlight,
    NewEntryRequest,
)

Make = Callable[[str], ReviewSession]


def n_of(s: ReviewSession, prefix: str) -> int:
    return next(ln.n for ln in s.transcript.lines if ln.text.startswith(prefix))


def hl(s: ReviewSession, prefix: str, sub: str | None = None) -> Highlight:
    n = n_of(s, prefix)
    text = s.lines[n].text
    sub = sub or text
    start = text.index(sub)
    # UTF-16 length = code points here (no astral characters in the samples)
    return Highlight(line_start=n, line_end=n, start_utf16=start, end_utf16=start + len(sub))


def entry_for(s: ReviewSession, prefix: str) -> str:
    n = n_of(s, prefix)
    return next(e.entry_id for e in s.entries.values() if e.line_start <= n <= e.line_end)


def confirm_all(s: ReviewSession) -> None:
    for eid in list(s.entries):
        s.act(eid, EntryAction(action="confirm"))


def test_nothing_is_preconfirmed(make_session: Make) -> None:
    s = make_session("sample_de.txt")
    assert all(e.status is EntryStatus.PROPOSED for e in s.entries.values())
    assert s.view()["matrix"]["occupations"] == {}  # nothing counted before a decision
    assert s.blockers() == [f"undecided:{len(s.entries)}"]


def test_confirm_counts_and_reject_removes(make_session: Make) -> None:
    s = make_session("sample_de.txt")
    qa = entry_for(s, "09/2018")
    s.act(qa, EntryAction(action="confirm"))
    assert s.view()["matrix"]["occupations"]["rc_qa_tester"]["months"] == 30
    s.act(qa, EntryAction(action="reject"))
    assert s.view()["matrix"]["occupations"] == {}


def test_any_edit_resets_to_proposed(make_session: Make) -> None:
    s = make_session("sample_de.txt")
    qa = entry_for(s, "09/2018")
    s.act(qa, EntryAction(action="confirm"))
    s.act(qa, EntryAction(action="change_employment", employment_type="part_time"))  # type: ignore[arg-type]
    assert s.entries[qa].status is EntryStatus.PROPOSED and s.entries[qa].edited
    s.act(qa, EntryAction(action="confirm"))
    s.fix(qa, FixRequest(field="employer", highlight=hl(s, "Muster Systems")))
    assert s.entries[qa].status is EntryStatus.PROPOSED


def test_blocking_error_prevents_confirm(make_session: Make) -> None:
    s = make_session("sample_de.txt")
    qa = entry_for(s, "09/2018")
    s.fix(qa, FixRequest(field="dates", highlight=hl(s, "Muster Systems")))  # no date there
    assert "E_DATE_PARSE" in s.entries[qa].blocking
    with pytest.raises(ReviewError) as e:
        s.act(qa, EntryAction(action="confirm"))
    assert e.value.code == "E_CONFIRM_BLOCKED"
    s.fix(qa, FixRequest(field="dates", highlight=hl(s, "09/2018", "09/2018 – 02/2021")))
    assert not s.entries[qa].blocking
    s.act(qa, EntryAction(action="confirm"))


def test_title_fix_with_pen_sets_verified_category(make_session: Make) -> None:
    s = make_session("sample_de.txt")
    it = entry_for(s, "2017")
    s.fix(it, FixRequest(field="title", highlight=hl(s, "2017", "IT-Support"),
                         role_category_id="rc_it_support"))  # fmt: skip
    e = s.entries[it]
    assert e.role_category_id == "rc_it_support" and e.category_verified
    assert s.entry_view(e)["title_text"] == "IT-Support"
    # a pen whose keyword is absent is kept but stays unverified (never used for speed)
    s.fix(it, FixRequest(field="title", highlight=hl(s, "Stadtwerke"),
                         role_category_id="rc_backend_dev"))  # fmt: skip
    assert not s.entries[it].category_verified


def test_unverified_category_never_counts(make_session: Make) -> None:
    s = make_session("sample_de.txt")
    qa = entry_for(s, "09/2018")
    s.act(qa, EntryAction(action="change_category", role_category_id="rc_designer"))
    assert not s.entries[qa].category_verified
    s.act(qa, EntryAction(action="confirm"))
    v = s.view()["matrix"]
    assert "rc_designer" not in v["occupations"]
    assert "category:rc_designer" in v["unverified"]


def test_highlight_validation(make_session: Make) -> None:
    s = make_session("sample_twocol_hidden.pdf")
    eid = next(iter(s.entries))
    hidden = next(ln.n for ln in s.transcript.lines if ln.withheld and ln.n > 10)
    bad = [
        Highlight(line_start=hidden, line_end=hidden, start_utf16=0, end_utf16=3),  # withheld
        Highlight(line_start=999, line_end=999, start_utf16=0, end_utf16=1),  # no such line
        Highlight(line_start=5, line_end=4, start_utf16=0, end_utf16=1),  # reversed
        Highlight(line_start=5, line_end=5, start_utf16=0, end_utf16=9999),  # past the end
    ]
    for h in bad:
        with pytest.raises(ReviewError) as e:
            s.add(NewEntryRequest(highlight=h))
        assert e.value.code == "E_OFFSET"
    with pytest.raises(ReviewError):
        s.fix(eid, FixRequest(field="title", highlight=bad[0]))


def test_reviewer_added_entry_is_marked(make_session: Make) -> None:
    s = make_session("sample_de.txt")
    n = n_of(s, "2017")
    e = s.add(NewEntryRequest(highlight=Highlight(line_start=n, line_end=n + 1, start_utf16=0,
                              end_utf16=5), entry_type=EntryType.JOB))  # fmt: skip
    assert e.origin == "reviewer" and e.status is EntryStatus.PROPOSED
    assert "W_OVERLAP" in e.warnings


def test_seal_requires_decisions_and_acknowledgement(make_session: Make, tmp_path: Path) -> None:
    s = make_session("sample_twocol_hidden.pdf")
    with pytest.raises(ReviewError) as e:
        s.seal(tmp_path)
    assert e.value.code == "E_NOT_READY"
    confirm_all(s)
    assert s.blockers() == ["hidden_text_not_acknowledged"]
    s.acknowledge()
    p = s.seal(tmp_path)
    assert p.review_status == "CONFIRMED_UNEDITED"
    assert p.seal.esco_version == "none" and p.seal.embedding_model == "none"
    with pytest.raises(ReviewError) as e:  # sealed is final
        s.act(next(iter(s.entries)), EntryAction(action="reopen"))
    assert e.value.code == "E_SEALED"


def test_seal_is_reproducible_and_text_free(make_session: Make, tmp_path: Path) -> None:
    hashes = []
    for i in range(2):
        s = make_session("sample_de.txt")
        confirm_all(s)
        ws = tmp_path / f"w{i}"
        ws.mkdir()
        p = s.seal(ws)
        assert p.profile_sha256 == profile_hash(p)
        hashes.append(p.profile_sha256)
        body = (ws / "profile.json").read_text(encoding="utf-8")
        for secret in ("Alex", "Beispiel Software", "example.org", "Selenium", "Berlin"):
            assert secret not in body
        records = s.audit.records
        assert verify_chain(records)
        dump = json.dumps(records, ensure_ascii=False)
        for secret in ("Alex", "Muster Systems", "Softwareentwickler", "Selenium"):
            assert secret not in dump
    assert hashes[0] == hashes[1]


def test_edit_changes_review_status(make_session: Make, tmp_path: Path) -> None:
    s = make_session("sample_de.txt")
    qa = entry_for(s, "09/2018")
    s.fix(qa, FixRequest(field="employer", highlight=hl(s, "Muster Systems")))
    confirm_all(s)
    assert s.seal(tmp_path).review_status == "CONFIRMED_WITH_EDIT"
