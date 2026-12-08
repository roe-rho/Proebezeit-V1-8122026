import pytest

from eval.scorer import PRF, Entry, iou, macro_field_f1, match, score_cv


def e(a: int, b: int, **f: object) -> Entry:
    return Entry(a, b, f)


def test_iou_edges() -> None:
    assert iou(e(1, 4), e(1, 4)) == 1.0
    assert iou(e(1, 4), e(5, 8)) == 0.0
    assert iou(e(1, 4), e(3, 6)) == pytest.approx(2 / 6)


def test_invalid_range_rejected() -> None:
    with pytest.raises(ValueError):
        Entry(5, 4)
    with pytest.raises(ValueError):
        Entry(0, 2)


def test_hungarian_prefers_global_optimum() -> None:
    gold = [e(5, 8), e(10, 13)]
    pred = [e(10, 13), e(5, 8)]
    assert sorted(match(pred, gold)) == [(0, 1), (1, 0)]


def test_low_iou_is_unmatched_and_empty_inputs() -> None:
    assert match([e(1, 10)], [e(10, 20)]) == []
    assert match([], [e(1, 2)]) == []
    s = score_cv([], [e(1, 2, entry_type="job")])
    assert s.entries == PRF(0, 0, 1)
    assert s.fields["entry_type"] == PRF(0, 0, 1)


def test_field_counts_pilot_fixture() -> None:
    gold = [
        e(5, 8, entry_type="job", role_category_id="rc_qa_tester", start_ym=(2021, 3)),
        e(10, 13, entry_type="job", role_category_id="rc_backend_dev", start_ym=(2018, 9)),
        e(15, 17, entry_type="job", role_category_id="rc_it_support", start_ym=(2017, 1)),
    ]
    pred = [
        e(5, 8, entry_type="job", role_category_id="rc_qa_tester", start_ym=(2021, 3)),
        e(10, 13, entry_type="job", role_category_id="rc_qa_tester", start_ym=(2018, 9)),
    ]  # whole-CV style miss of the third entry + one wrong category
    s = score_cv(pred, gold)
    assert s.entries == PRF(2, 0, 1)
    assert s.fields["role_category_id"] == PRF(1, 1, 2)
    assert s.fields["start_ym"] == PRF(2, 0, 1)
    assert s.entries.recall == pytest.approx(2 / 3)
    assert 0 < macro_field_f1(s) < 1


def test_prf_zero_division() -> None:
    z = PRF(0, 0, 0)
    assert (z.precision, z.recall, z.f1) == (0.0, 0.0, 0.0)
