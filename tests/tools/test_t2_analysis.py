"""Tests for tools/t2/analysis.py, part 1, IDs AN-01..AN-26 (T2 lines 18-21, 28, 89, 96-99).

Synthetic matrices only: no item, answer or receipt is read. numpy's corrcoef is the independent
reference for φ; the rate-free value is worked by hand.
"""

import math
from fractions import Fraction

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from tools.t2 import analysis as an

FAMILIES = {"haiku": "claude", "sonnet": "claude", "opus": "claude", "qwen": "q", "gemma": "g"}


@given(st.integers(2, 60).flatmap(lambda n: st.tuples(
    st.lists(st.integers(0, 1), min_size=n, max_size=n),
    st.lists(st.integers(0, 1), min_size=n, max_size=n))))  # fmt: skip
def test_an01_phi_is_the_pearson_correlation_and_undefined_for_a_constant_vector(
    pair: tuple[list[int], list[int]],
) -> None:
    a, b = pair
    value = an.phi(a, b)
    if len(set(a)) < 2 or len(set(b)) < 2:
        assert value is None
    else:
        assert value == pytest.approx(float(np.corrcoef(a, b)[0, 1]), abs=1e-12)


def matrix(seed: int, n: int = 200) -> dict[str, list[int]]:
    rng = np.random.default_rng(seed)  # a synthetic matrix: no T2 seed is used
    shared = rng.random(n) < 0.3
    out = {}
    for model, family in FAMILIES.items():
        own = rng.random(n) < 0.2
        claude = family == "claude"
        out[model] = [int(x) for x in ((shared & (rng.random(n) < 0.8)) if claude else own) | own]
    return out


def reference(errs: dict[str, list[int]]) -> float:
    within: list[float] = []
    cross: list[float] = []
    names = sorted(errs)
    for i, m in enumerate(names):
        for n in names[i + 1 :]:
            r = float(np.corrcoef(errs[m], errs[n])[0, 1])
            (within if FAMILIES[m] == FAMILIES[n] else cross).append(r)
    return float(np.mean(within) - np.mean(cross))


def test_an02_d_t_is_the_within_mean_minus_the_cross_mean_with_equal_pair_weights() -> None:
    errs = matrix(1)
    result = an.d_t(errs, FAMILIES)
    assert (len(result.pairs), result.evaluable, result.excluded) == (10, True, [])
    assert result.d_t == pytest.approx(reference(errs), abs=1e-12)
    assert result.d_t is not None
    assert result.d_t > 0  # the synthetic Claude tiers share an error source


def test_an03_a_constant_model_is_excluded_with_its_pairs_and_counted() -> None:
    errs = matrix(2)
    errs["opus"] = [0] * 200
    result = an.d_t(errs, FAMILIES)
    assert (result.excluded, len(result.pairs), result.error_counts["opus"]) == (["opus"], 6, 0)
    assert result.evaluable  # haiku-sonnet is still one within-family pair
    errs["sonnet"] = [1] * 200
    gone = an.d_t(errs, FAMILIES)
    assert (gone.evaluable, gone.d_t, gone.excluded) == (False, None, ["opus", "sonnet"])


def test_an04_fewer_than_two_cross_family_pairs_is_not_evaluable() -> None:
    errs = matrix(3)
    errs["qwen"], errs["gemma"] = [0] * 200, [1] * 200
    result = an.d_t(errs, FAMILIES)
    assert (result.cross, result.evaluable, result.d_t) == (None, False, None)


def test_an05_the_rate_free_correlation_by_hand() -> None:
    # table: 30 both, 10 a only, 10 b only, 50 neither; p_m = p_n = p_min = 0.4
    a = [1] * 30 + [1] * 10 + [0] * 10 + [0] * 50
    b = [1] * 30 + [0] * 10 + [1] * 10 + [0] * 50
    odds = (30.5 * 50.5) / (10.5 * 10.5)
    w = odds ** ((1 - 0 - (0.5 - 0.4) ** 2) / 2)
    assert an.rate_free(a, b) == pytest.approx((w - 1) / (w + 1), abs=1e-12)
    assert an.rate_free(a, b) == pytest.approx(0.5735, abs=1e-4)
    assert an.rate_free([0] * 4, [0, 1, 0, 1]) is None


def test_an06_rate_sensitive_only_when_the_signs_differ() -> None:
    assert an.differ_in_sign(0.1, -0.1)
    assert an.differ_in_sign(0.1, 0.0)
    assert not an.differ_in_sign(0.1, 0.2)
    assert not an.differ_in_sign(None, -0.1)
    assert not an.report(outcomes(matrix(1)), FAMILIES).rate_sensitive


def outcomes(errs: dict[str, list[int]]) -> dict[str, list[an.Outcome]]:
    return {m: ["wrong" if x else "correct" for x in e] for m, e in errs.items()}


def test_an07_the_parsing_sensitivity_drops_any_item_a_model_left_unparseable() -> None:
    outs = outcomes(matrix(4))
    outs["qwen"][:11] = ["unparseable"] * 11
    outs["haiku"][5:7] = ["unparseable"] * 2
    result = an.report(outs, FAMILIES)
    assert (result.parsing_removed, result.unparseable["qwen"], result.unparseable["haiku"]) == (
        11, 11, 2)  # fmt: skip
    assert result.many_unparseable == ["qwen"]  # more than 10 (line 99); 10 is not flagged
    errs = {m: [0 if x == "correct" else 1 for x in o][11:] for m, o in outs.items()}
    assert result.parsing.d_t == pytest.approx(an.d_t(errs, FAMILIES).d_t, abs=1e-12)
    assert result.primary.error_counts["qwen"] == sum(1 for x in outs["qwen"] if x != "correct")


def test_an08_n_eff_is_k_over_one_plus_k_minus_one_mean_phi() -> None:
    same = [0, 1, 1, 0, 1, 0]
    assert an.n_eff({"a": same, "b": same, "c": same}) == pytest.approx(1.0)
    errs = matrix(5)
    tiers = (("haiku", "opus"), ("haiku", "sonnet"), ("opus", "sonnet"))
    rho = np.mean([np.corrcoef(errs[m], errs[n])[0, 1] for m, n in tiers])
    claude = an.report(outcomes(errs), FAMILIES).n_eff_family["claude"]
    assert claude == pytest.approx(3 / (1 + 2 * rho), abs=1e-12)
    assert an.n_eff({"a": same, "b": [0] * 6}) is None  # one model with a defined φ
    assert not math.isnan(an.report(outcomes(errs), FAMILIES).n_eff or math.nan)


def test_an09_inputs_are_checked() -> None:
    with pytest.raises(ValueError, match="unknown outcome"):
        an.errors(["correct", "skipped"])  # type: ignore[list-item]
    with pytest.raises(ValueError, match="same retained items"):
        an.phi([0, 1], [0, 1, 1])
    with pytest.raises(ValueError, match="model family"):
        an.d_t({"a": [0, 1]}, {"b": "x"})
    with pytest.raises(ValueError, match="every retained item"):
        an.report({"a": ["correct"], "b": ["correct", "wrong"]}, {"a": "x", "b": "y"})


# AN-10..AN-15: Fable on #158 (m-1, m-2, m-5, m-6): each pins a rule a single-line mutant broke.
def test_an10_the_rate_free_correlation_with_unequal_rates_above_one_half() -> None:
    # table: 55 both, 25 a only, 5 b only, 15 neither; p_m = 0.8, p_n = 0.6, p_min = 0.2
    a = [1] * 55 + [1] * 25 + [0] * 5 + [0] * 15
    b = [1] * 55 + [0] * 25 + [1] * 5 + [0] * 15
    odds = (55.5 * 15.5) / (25.5 * 5.5)
    w = odds ** ((1 - 0.2 / 5 - (0.5 - 0.2) ** 2) / 2)
    for x, y in ((a, b), (b, a)):  # |p_m - p_n| either way round
        assert an.rate_free(x, y) == pytest.approx((w - 1) / (w + 1), abs=1e-12)
        assert an.rate_free(x, y) == pytest.approx(0.37523, abs=1e-5)


def test_an11_report_uses_the_rate_free_scale_and_flags_a_sign_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    errs = matrix(6)
    result = an.report(outcomes(errs), FAMILIES)
    assert result.rate_free.d_t == pytest.approx(an.d_t(errs, FAMILIES, "rate_free").d_t)
    assert result.rate_free.d_t != pytest.approx(result.primary.d_t)
    monkeypatch.setattr(an, "rate_free", lambda x, y: -(an.phi(x, y) or 0.0))
    flipped = an.report(outcomes(errs), FAMILIES)
    assert flipped.rate_free.d_t == pytest.approx(-(result.primary.d_t or 0.0))
    assert flipped.rate_sensitive is True


def test_an12_zero_is_its_own_sign_and_rounding_residue_is_zero() -> None:
    assert an.differ_in_sign(-0.1, 0.0)
    assert not an.differ_in_sign(0.0, 0.0)
    assert not an.differ_in_sign(1e-17, -1e-17)
    assert [an.sign(x) for x in (-0.5, -1e-17, 0.0, 1e-17, 0.5)] == [-1, 0, 0, 0, 1]
    same = [0, 1, 1, 0, 1, 0, 0, 1]
    tied = {"haiku": same, "sonnet": same, "opus": same, "qwen": same, "gemma": same}
    tie = an.d_t(tied, FAMILIES).d_t  # every φ is 1, so D_t is exactly 0
    assert tie is not None
    assert an.sign(tie) == 0


def test_an13_parsing_removes_every_models_unparseable_items_and_flags_only_above_10() -> None:
    outs = outcomes(matrix(7))
    outs["qwen"][:10] = ["unparseable"] * 10
    outs["gemma"][20:31] = ["unparseable"] * 11
    outs["haiku"][150:152] = ["unparseable"] * 2
    result = an.report(outs, FAMILIES)
    assert (result.parsing_removed, result.many_unparseable) == (23, ["gemma"])
    drop = set(range(10)) | set(range(20, 31)) | {150, 151}
    errs = {m: [0 if x == "correct" else 1 for i, x in enumerate(o) if i not in drop]
            for m, o in outs.items()}  # fmt: skip
    assert result.parsing.d_t == pytest.approx(an.d_t(errs, FAMILIES).d_t, abs=1e-12)


def test_an14_overall_n_eff_and_exactly_two_cross_pairs() -> None:
    errs = matrix(8)
    names = sorted(errs)
    rho = np.mean([np.corrcoef(errs[m], errs[n])[0, 1]
                   for i, m in enumerate(names) for n in names[i + 1 :]])  # fmt: skip
    assert an.report(outcomes(errs), FAMILIES).n_eff == pytest.approx(5 / (1 + 4 * rho))
    three = {m: errs[m] for m in ("haiku", "sonnet", "qwen")}
    result = an.d_t(three, {m: FAMILIES[m] for m in three})
    assert (len(result.pairs), result.evaluable) == (3, True)  # one within, two cross


def test_an15_edges_infinite_n_eff_and_non_binary_vectors() -> None:
    a = [0, 1, 1, 0, 1, 0]
    assert an.n_eff({"a": a, "b": [1 - x for x in a]}) == math.inf  # mean φ = -1, k = 2
    with pytest.raises(ValueError, match="only 0 and 1"):
        an.phi([1, 2], [0, 1])


# AN-16..AN-21: part 2, the item bootstrap and the verdict (lines 25-30, 90-95; COMMON §2).
def resampled_reference(errs: dict[str, list[int]], rng: np.random.Generator,
                        count: int) -> list[float | None]:  # fmt: skip
    """D_t on each resample recomputed with part 1's d_t: the means, kept whenever both exist."""
    n = len(next(iter(errs.values())))
    full = an.d_t(errs, FAMILIES)
    out: list[float | None] = []
    for _ in range(count):
        idx = rng.integers(0, n, size=n)
        drawn = {m: [e[i] for i in idx] for m, e in errs.items() if m not in full.excluded}
        result = an.d_t(drawn, {m: FAMILIES[m] for m in drawn})
        out.append(None if result.within is None or result.cross is None
                   else result.within - result.cross)  # fmt: skip
    return out


def test_an16_each_resample_recomputes_d_t_on_one_draw_of_n_indices() -> None:
    errs = matrix(11, n=60)
    result = an.bootstrap(errs, FAMILIES, np.random.default_rng(3), resamples=400)
    ref = [v for v in resampled_reference(errs, np.random.default_rng(3), 400) if v is not None]
    assert result["discarded"] == 400 - len(ref)
    lower, upper = np.percentile(ref, [2.5, 97.5], method="linear")
    assert (result["lower"], result["upper"]) == (pytest.approx(lower), pytest.approx(upper))
    assert result["kept_only_interval"] == (result["lower"], result["upper"])  # lower first
    assert result["lower"] < result["upper"]


def test_an17_one_generator_draws_recon_then_testgen() -> None:
    recon, testgen = matrix(12, n=50), matrix(13, n=50)
    both = an.verdict({"recon.faulted": recon, "testgen.mutant": testgen}, FAMILIES,
                      seed=4, resamples=200)  # fmt: skip
    rng = np.random.default_rng(4)
    first = an.bootstrap(recon, FAMILIES, rng, 200)
    second = an.bootstrap(testgen, FAMILIES, rng, 200)  # continues the same stream
    assert both["families"]["recon.faulted"]["lower"] == first["lower"]
    assert both["families"]["testgen.mutant"]["lower"] == second["lower"]
    fresh = an.bootstrap(testgen, FAMILIES, np.random.default_rng(4), 200)
    assert fresh["lower"] != second["lower"]
    with pytest.raises(ValueError, match="in that order"):
        an.verdict({"testgen.mutant": testgen, "recon.faulted": recon}, FAMILIES, seed=4)


def test_an18_more_than_10_percent_discarded_is_not_evaluable_and_fails() -> None:
    errs = matrix(14, n=20)
    errs["haiku"] = [1] + [0] * 19  # one error: constant in about 36% of resamples
    errs["opus"] = [1] * 20  # excluded: haiku-sonnet is the only within pair
    result = an.bootstrap(errs, FAMILIES, np.random.default_rng(5), resamples=500)
    assert result["discarded"] / 500 > an.DISCARD_LIMIT
    assert (result["evaluable"], result["passed"], result["lower"], result["upper"]) == (
        False, False, None, None)  # fmt: skip
    assert result["constant_share"]["opus"] == 1.0
    assert 0.25 < result["constant_share"]["haiku"] < 0.5


def test_an19_the_verdict_needs_a_positive_d_t_and_lower_bound_on_both_families() -> None:
    strong = matrix(15)
    noise = np.random.default_rng(16)  # independent tiers; each local model copies one tier
    against = {m: [int(x) for x in noise.random(200) < 0.3] for m in ("haiku", "sonnet", "opus")}
    against |= {"qwen": against["haiku"], "gemma": against["sonnet"]}
    good = an.verdict({"recon.faulted": strong, "testgen.mutant": matrix(17)}, FAMILIES,
                      seed=6, resamples=300)  # fmt: skip
    assert good["passed"] is True
    assert all(r["lower"] > 0 for r in good["families"].values())
    bad = an.verdict({"recon.faulted": strong, "testgen.mutant": against}, FAMILIES,
                     seed=6, resamples=300)  # fmt: skip
    assert (bad["passed"], bad["families"]["recon.faulted"]["passed"]) == (False, True)


def test_an20_counts_shares_and_the_underpowered_label() -> None:
    errs = matrix(18, n=150)
    result = an.bootstrap(errs, FAMILIES, np.random.default_rng(7), resamples=100)
    assert result["error_counts"] == {m: sum(e) for m, e in errs.items()}
    assert set(result["constant_share"]) == set(FAMILIES)
    assert (result["items"], result["underpowered"]) == (150, True)
    assert an.bootstrap(matrix(18), FAMILIES, np.random.default_rng(7), 10)["underpowered"] is False


def test_an21_the_declared_seed_and_resample_count() -> None:
    assert (20261022, 10_000, Fraction(1, 10)) == (an.SEED, an.RESAMPLES, an.DISCARD_LIMIT)
    assert an.TASK_FAMILIES == ("recon.faulted", "testgen.mutant")


# AN-22..AN-24: Fable on #159 (B-1, B-2, m-1).
def test_an22_the_pass_needs_both_a_positive_d_t_and_a_positive_lower_bound() -> None:
    assert an.threshold(0.1, 0.01) is True
    for point, lower in ((0.1, -0.01), (0.1, 0.0), (-0.01, 0.02), (0.0, 0.01), (None, 0.1),
                         (0.1, None)):  # fmt: skip
        assert an.threshold(point, lower) is False
    assert an.within_discard_limit(1000, 10_000)
    assert not an.within_discard_limit(1001, 10_000)
    found = an.bootstrap(matrix(202, n=40), FAMILIES, np.random.default_rng(8), 300)
    assert found["d_t"] > 0
    assert found["lower"] <= 0
    assert found["passed"] is False


def test_an23_constant_shares_are_measured_for_every_kept_model() -> None:
    lone = {m: [0] * 20 for m in FAMILIES} | {"haiku": [1] + [0] * 19}
    result = an.bootstrap(lone, FAMILIES, np.random.default_rng(9), 500)
    assert 0.25 < result["constant_share"]["haiku"] < 0.5  # about 0.36, not 1.0 (B-1)
    assert result["constant_share"]["opus"] == 1.0
    errs = matrix(19, n=20) | {"qwen": [0] + [1] * 19}  # all ones in about 36% of draws
    share = an.bootstrap(errs, FAMILIES, np.random.default_rng(10), 500)["constant_share"]["qwen"]
    assert 0.25 < share < 0.5


def test_an24_underpowered_is_fewer_than_160_items_on_either_family() -> None:
    rng = np.random.default_rng(11)
    assert an.bootstrap(matrix(20, n=160), FAMILIES, rng, 10)["underpowered"] is False
    assert an.bootstrap(matrix(20, n=159), FAMILIES, rng, 10)["underpowered"] is True
    both = an.verdict({"recon.faulted": matrix(21, n=150), "testgen.mutant": matrix(22)},
                      FAMILIES, seed=12, resamples=20)  # fmt: skip
    assert both["underpowered"] is True


def test_an25_not_evaluable_fails_even_with_a_positive_interval() -> None:
    """Fable on #159, B-3: K2 counts not evaluable as a fail, whatever the kept resamples say."""
    one = [1] + [0] * 19
    errs = {"haiku": one, "sonnet": one, "opus": [1] * 20, "qwen": [0, 1] * 10,
            "gemma": [1, 0] * 10}  # fmt: skip
    result = an.bootstrap(errs, FAMILIES, np.random.default_rng(13), 500)
    raw_lower, raw_upper = result["kept_only_interval"]
    assert raw_lower is not None
    assert raw_upper is not None
    assert result["d_t"] > 0
    assert raw_lower > 0
    assert result["discarded"] > 50  # more than 10% of 500
    assert (result["evaluable"], result["passed"]) == (False, False)


def test_an26_a_bootstrap_needs_a_resample() -> None:
    with pytest.raises(ValueError, match="at least one resample"):
        an.bootstrap(matrix(23, n=20), FAMILIES, np.random.default_rng(14), 0)
