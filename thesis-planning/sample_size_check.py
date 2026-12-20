"""Planning simulation: how many test CVs are needed?

Run:  python sample_size_check.py      (needs NumPy only; takes a few minutes)

These are planning assumptions, not results.
- Every CV appears in 3 layouts (B, C and D pooled). CVs differ in difficulty (SD 0.8), and so do claims (SD 1.0).
- Wrong extra claims follow a Poisson distribution: 0.3 per true claim on average, times a CV-specific factor.
- The better order finds claims more often and makes fewer wrong claims.
- F1 is pooled over CVs. Whole CVs are resampled, and both orders use the same resample.

Three cases:
- even:      6 claims per CV; better order helps every CV equally
- realistic: 8 claims per CV; better order helps only the layout-dependent half, by differing amounts (SD 0.5)
- harsh:     6 claims per CV; as realistic, but the help differs a lot between CVs (SD 1.0)

Decision rules (95% percentile bootstrap interval of the F1 difference):
- "detected": the whole interval lies above 0
- "equal":    the whole interval lies within -0.05 and +0.05
"""
import numpy as np

SEED = 20261217
SIMULATIONS = 2000  # simulated studies per row; chances are exact to about +/- 2 points
RESAMPLES = 1000    # bootstrap resamples per study (the real analysis uses 10,000)
MARGIN = 0.05
CASES = {           # claims per CV, only half the CVs affected, SD of the effect between CVs
    "even": (6, False, 0.0),
    "realistic": (8, True, 0.5),
    "harsh": (6, True, 1.0),
}
GAINS = {"none": (0.0, 1.0), "about 0.04": (0.23, 0.885), "about 0.07": (0.4, 0.8)}  # (effect, false-claim factor)
SIZES = (12, 18, 24, 30, 36, 48)


def simulate_counts(rng, n, case, gain, layouts=3):
    claims, half_only, effect_sd = CASES[case]
    effect, fp_factor = GAINS[gain]
    difficulty = 0.5 + rng.normal(0, 0.8, (n, 1)) + rng.normal(0, 1.0, (n, claims))
    extra = 0.3 * claims * np.exp(rng.normal(0, 0.5, n))
    share = np.where(np.arange(n) < n // 2, 2.0, 0.0) if half_only else np.ones(n)  # same average effect
    effects = (effect * share + rng.normal(0, effect_sd, n))[:, None]
    factor = 1 - (1 - fp_factor) * share
    tp, fp = np.zeros((2, n)), np.zeros((2, n))
    for order in (0, 1):
        p = 1 / (1 + np.exp(-(difficulty + effects * order)))
        for _ in range(layouts):
            tp[order] += (rng.random((n, claims)) < p).sum(1)
            fp[order] += rng.poisson(extra * (factor if order else 1))
    return tp, fp, claims * layouts


def resample(rng, n, half_only):
    """Draw whole CVs; keep the two halves at their planned sizes when the design has two halves."""
    if not half_only:
        return rng.multinomial(n, np.ones(n) / n, RESAMPLES)
    h = n // 2
    return np.hstack([rng.multinomial(h, np.ones(h) / h, RESAMPLES) for _ in range(2)])


def f1(tp, fp, true):
    return 2 * tp / (tp + fp + true)


def interval(rng, tp, fp, per_cv, half_only):
    n = tp.shape[1]
    w = resample(rng, n, half_only)
    diff = f1(w @ tp[1], w @ fp[1], per_cv * n) - f1(w @ tp[0], w @ fp[0], per_cv * n)
    return np.percentile(diff, [2.5, 97.5])


def study(n, case, gain):
    rng = np.random.default_rng([SEED, n, list(CASES).index(case), list(GAINS).index(gain)])
    detected = equal = 0
    gains, halves = [], []
    for _ in range(SIMULATIONS):
        tp, fp, per_cv = simulate_counts(rng, n, case, gain)
        low, high = interval(rng, tp, fp, per_cv, CASES[case][1])
        detected += low > 0
        equal += low > -MARGIN and high < MARGIN
        halves.append((high - low) / 2)
        gains.append(f1(tp[1].sum(), fp[1].sum(), per_cv * n) - f1(tp[0].sum(), fp[0].sum(), per_cv * n))
    return np.mean(gains), np.mean(halves), detected / SIMULATIONS, equal / SIMULATIONS


def rule(case, gain="about 0.07", practice=12, planned=24):
    """Rejected idea: let 12 practice CVs in layouts B and C (D is test-only) decide between 24 and 30.

    The estimate from 12 CVs is too rough, so the rule is close to a coin flip in the realistic case.
    """
    rng = np.random.default_rng([SEED, 99, list(CASES).index(case)])
    expected = []
    for _ in range(SIMULATIONS):
        tp, fp, per_cv = simulate_counts(rng, practice, case, gain, layouts=2)
        low, high = interval(rng, tp, fp, per_cv, CASES[case][1])
        expected.append((high - low) / 2 * (practice / planned) ** 0.5)
    expected = np.array(expected)
    return np.mean(expected), np.percentile(expected, [10, 90]), np.mean(expected > MARGIN)


if __name__ == "__main__":
    print(f"seed {SEED}, {SIMULATIONS} studies per row, {RESAMPLES} resamples, NumPy {np.__version__}")
    print("case       gain        CVs  measured  uncertainty  detected  equal")
    for case in CASES:
        for gain in GAINS:
            for n in SIZES:
                g, h, d, e = study(n, case, gain)
                print(f"{case:10s} {gain:10s} {n:4d}  {g:+8.3f}  +/-{h:8.3f}  {d:8.1%}  {e:5.1%}")
    print("\nRejected rule: use 30 test CVs if the uncertainty expected for 24, estimated from 12 practice CVs, is above 0.05")
    for case in CASES:
        m, (lo, hi), p = rule(case)
        print(f"{case:10s} expected uncertainty {m:.3f} (middle 80%: {lo:.3f} to {hi:.3f}), rule chooses 30 in {p:.0%}")
