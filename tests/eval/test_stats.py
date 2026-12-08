import pytest

from eval.stats import (
    bootstrap_ci,
    holm,
    mcnemar_exact_p,
    mcnemar_from_pairs,
    paired_bootstrap_ci,
    paired_permutation_p,
)


def test_bootstrap_is_seeded_and_brackets_mean() -> None:
    v = [0.6, 0.7, 0.8, 0.9, 1.0]
    a = bootstrap_ci(v, n_resamples=2000, seed=1)
    assert a == bootstrap_ci(v, n_resamples=2000, seed=1)
    mean, lo, hi = a
    assert mean == pytest.approx(0.8)
    assert lo <= mean <= hi


def test_bootstrap_constant_and_empty() -> None:
    assert bootstrap_ci([0.5, 0.5, 0.5]) == (0.5, 0.5, 0.5)
    with pytest.raises(ValueError):
        bootstrap_ci([])


def test_paired_bootstrap_length_mismatch() -> None:
    with pytest.raises(ValueError):
        paired_bootstrap_ci([1.0], [1.0, 2.0])


def test_permutation_identical_arms_p_is_one() -> None:
    assert paired_permutation_p([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], n_permutations=500) == 1.0


def test_permutation_clear_effect_small_p() -> None:
    a = [1.0] * 20
    b = [0.0] * 20
    assert paired_permutation_p(a, b, n_permutations=2000) < 0.01


def test_mcnemar_exact_values() -> None:
    assert mcnemar_exact_p(0, 0) == 1.0
    assert mcnemar_exact_p(0, 6) == pytest.approx(0.03125)
    assert mcnemar_exact_p(3, 3) == 1.0
    with pytest.raises(ValueError):
        mcnemar_exact_p(-1, 2)
    assert mcnemar_from_pairs([True] * 6, [False] * 6) == pytest.approx(0.03125)


def test_holm_known_example() -> None:
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert holm([0.9, 0.8]) == pytest.approx([1.0, 1.0])  # 2 x 0.8 capped at 1
    assert holm([]) == []
