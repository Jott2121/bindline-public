"""Tests for tools/t2/result.py, IDs RS-01..RS-10: the T2 receipt body from error matrices.

Synthetic records only; seeds below are not T2's.
"""

import inspect
import json
from collections.abc import Callable

import numpy as np
import pytest
from tools.t2 import analysis, matrix, result
from tools.t2.matrix import Record

FAMILIES = {"haiku": "claude", "sonnet": "claude", "opus": "claude", "qwen": "q", "gemma": "g"}


def records(family: str, seed: int, n: int = 60) -> list[Record]:
    rng = np.random.default_rng(seed)
    shared = rng.random(n) < 0.3
    out = []
    for model, group in FAMILIES.items():
        own = rng.random(n) < 0.2
        wrong = (shared & (rng.random(n) < 0.8) | own) if group == "claude" else own
        out += [Record(family, f"{family}:{i:03d}", model, "answer",
                       "wrong" if w else "correct") for i, w in enumerate(wrong)]  # fmt: skip
    return out


def matrices(n: int = 60) -> dict[str, matrix.FamilyMatrix]:
    recs = records("recon.faulted", 31, n) + records("testgen.mutant", 32, n)
    expected = {f: [f"{f}:{i:03d}" for i in range(n)] for f in ("recon.faulted", "testgen.mutant")}
    return matrix.build(recs, FAMILIES, expected)


def test_rs01_the_body_carries_the_verdict_and_every_reported_line() -> None:
    body = result.analyse(matrices(), FAMILIES, seed=5, resamples=200)
    assert tuple(body["task_families"]) == ("recon.faulted", "testgen.mutant")
    family = body["task_families"]["recon.faulted"]
    for key in ("items_retained", "removed", "timeouts", "unparseable", "primary", "bootstrap",
                "rate_free", "rate_sensitive", "parsing", "parsing_removed", "many_unparseable",
                "n_eff", "n_eff_family"):  # fmt: skip
        assert key in family
    assert body["passed"] == all(f["bootstrap"]["passed"] for f in body["task_families"].values())
    assert (body["seed"], body["resamples"], body["test"]) == (5, 200, "T2")


def test_rs02_it_agrees_with_the_analysis_called_directly() -> None:
    mats = matrices()
    body = result.analyse(mats, FAMILIES, seed=6, resamples=150)
    errs = {t: {m: analysis.errors(o) for m, o in mats[t].outcomes.items()} for t in mats}
    direct = analysis.verdict(errs, FAMILIES, seed=6, resamples=150)
    for t in mats:
        got = body["task_families"][t]["bootstrap"]
        assert (got["lower"], got["upper"]) == (direct["families"][t]["lower"],
                                                direct["families"][t]["upper"])  # fmt: skip
        assert body["task_families"][t]["primary"]["d_t"] == pytest.approx(
            analysis.report(mats[t].outcomes, FAMILIES).primary.d_t)  # fmt: skip


def test_rs03_the_body_is_plain_json_with_infinity_written_as_a_string() -> None:
    same = [Record("recon.faulted", f"recon.faulted:{i:03d}", m, "answer",
                   "wrong" if (i % 2) == (m == "qwen") else "correct")
            for i in range(10) for m in FAMILIES]  # fmt: skip
    expected = {f: [f"{f}:{i:03d}" for i in range(10)] for f in ("recon.faulted", "testgen.mutant")}
    mats = matrix.build(same + records("testgen.mutant", 33, 10), FAMILIES, expected)
    body = result.analyse(mats, FAMILIES, seed=7, resamples=20)
    text = json.dumps(body, allow_nan=False)  # no NaN or Infinity in the receipt
    assert json.loads(text) == body
    pairs = body["task_families"]["recon.faulted"]["primary"]["pairs"]
    assert all("|" in k for k in pairs)


def test_rs04_task_families_must_come_in_order() -> None:
    mats = matrices(20)
    swapped = {"testgen.mutant": mats["testgen.mutant"], "recon.faulted": mats["recon.faulted"]}
    with pytest.raises(ValueError, match="in that order"):
        result.analyse(swapped, FAMILIES, seed=8, resamples=10)


def test_rs05_json_conversion_of_infinity_tuples_and_pair_keys() -> None:
    converted = result._json({"a": float("inf"), ("x", "y"): (1, -float("inf")), "n": None})
    assert converted == {"a": "inf", "x|y": [1, "-inf"], "n": None}


def test_rs06_every_value_matches_the_matrix_and_the_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fable on #162, B-1: a fixture with every exclusion and error kind, checked value by value."""
    f = "recon.faulted"
    changes = {(f"{f}:000", "qwen"): Record(f, f"{f}:000", "qwen", "fault"),
               (f"{f}:001", "opus"): Record(f, f"{f}:001", "opus", "answer", "cannot_run"),
               (f"{f}:002", "gemma"): Record(f, f"{f}:002", "gemma", "timeout")}  # fmt: skip
    for i in range(3, 14):  # 11 unparseable: more than 10 (line 99)
        changes[f"{f}:{i:03d}", "haiku"] = Record(
            f, f"{f}:{i:03d}", "haiku", "answer", "unparseable"
        )
    recs = [changes.get((r.item, r.model), r) for r in records(f, 34, 40)]
    expected = {t: [f"{t}:{i:03d}" for i in range(40)] for t in ("recon.faulted", "testgen.mutant")}
    mats = matrix.build(recs + records("testgen.mutant", 35, 40), FAMILIES, expected)
    body = result.analyse(mats, FAMILIES, seed=9, resamples=100)
    got, m = body["task_families"][f], mats[f]
    report = analysis.report(m.outcomes, FAMILIES)
    assert got["removed"] == {f"{f}:000": "fault", f"{f}:001": "adjudication cannot run"}
    assert (got["items_retained"], got["items"]) == (38, m.items)
    assert (got["timeouts"]["gemma"], got["unparseable"]["haiku"]) == (1, 11)
    assert (got["timeouts"], got["unparseable"]) == (m.timeouts, m.unparseable)
    assert got["primary"]["error_counts"] == report.primary.error_counts
    assert got["rate_free"]["d_t"] == pytest.approx(report.rate_free.d_t)
    assert got["rate_free"]["d_t"] != pytest.approx(got["primary"]["d_t"])
    assert got["parsing"]["d_t"] == pytest.approx(report.parsing.d_t)
    assert got["parsing"]["d_t"] != pytest.approx(got["primary"]["d_t"])
    assert (got["parsing_removed"], got["many_unparseable"]) == (11, ["haiku"])
    assert got["n_eff"] == pytest.approx(report.n_eff)
    assert got["n_eff_family"]["claude"] == pytest.approx(report.n_eff_family["claude"])
    assert set(got["bootstrap"]["constant_share"]) == set(FAMILIES)
    assert (body["underpowered"], got["bootstrap"]["underpowered"]) == (True, True)  # 38 < 160
    assert got["rate_sensitive"] is report.rate_sensitive
    for name in ("primary", "rate_free", "parsing"):  # every field, built here independently
        r = getattr(report, name)
        assert got[name] == {"d_t": r.d_t, "within": r.within, "cross": r.cross,
                             "pairs": {f"{a}|{b}": v for (a, b), v in r.pairs.items()},
                             "excluded": r.excluded, "error_counts": r.error_counts,
                             "evaluable": r.evaluable}  # fmt: skip
    assert body["model_families"] == FAMILIES
    other = body["task_families"]["testgen.mutant"]  # each family reads its own matrix
    assert (other["items"], other["removed"]) == (mats["testgen.mutant"].items, {})
    assert other["timeouts"] == mats["testgen.mutant"].timeouts
    monkeypatch.setattr(analysis, "differ_in_sign", lambda _a, _b: True)
    flagged = result.analyse(mats, FAMILIES, seed=9, resamples=20)
    assert flagged["task_families"][f]["rate_sensitive"] is True


def test_rs07_nan_numpy_scalars_and_a_separator_in_a_model_name() -> None:
    assert result._json({"x": np.float64(0.5), "k": np.int64(3)}) == {"x": 0.5, "k": 3}
    assert type(result._json(np.float64(0.5))) is float
    assert type(result._json(np.int64(3))) is int
    with pytest.raises(ValueError, match="never holds NaN"):
        result._json([float("nan")])
    with pytest.raises(ValueError, match="pair-key separator"):
        result.analyse(matrices(20), {"a|b": "x"}, seed=10, resamples=10)


def expected_family(m: matrix.FamilyMatrix, boot: dict[str, object]) -> dict[str, object]:
    """One task family's receipt block, built here from the matrix and the analysis."""
    report = analysis.report(m.outcomes, FAMILIES)

    def block(r: analysis.FamilyResult) -> dict[str, object]:
        return {"d_t": r.d_t, "within": r.within, "cross": r.cross,
                "pairs": {f"{a}|{b}": v for (a, b), v in r.pairs.items()},
                "excluded": r.excluded, "error_counts": r.error_counts,
                "evaluable": r.evaluable}  # fmt: skip

    built: dict[str, object] = json.loads(json.dumps({
        "items_retained": len(m.items), "items": m.items, "removed": m.removed,
        "timeouts": m.timeouts, "unparseable": m.unparseable,
        "primary": block(report.primary), "bootstrap": boot,
        "rate_free": block(report.rate_free), "rate_sensitive": report.rate_sensitive,
        "parsing": block(report.parsing), "parsing_removed": report.parsing_removed,
        "many_unparseable": report.many_unparseable, "n_eff": report.n_eff,
        "n_eff_family": report.n_eff_family}))  # fmt: skip
    return built


def test_rs08_both_families_match_whole_and_a_powered_run_can_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fable on #162: every block of both families, the bootstrap whole, and a true verdict."""
    g = "testgen.mutant"
    unreadable = {f"{g}:{i:03d}" for i in range(11)}  # qwen: more than 10 (line 99)
    testgen = [Record(r.family, r.item, r.model, r.outcome, "unparseable")
               if r.model == "qwen" and r.item in unreadable else r
               for r in records(g, 36, 170)]  # fmt: skip
    expected = {"recon.faulted": [f"recon.faulted:{i:03d}" for i in range(200)],
                g: [f"{g}:{i:03d}" for i in range(170)]}  # fmt: skip
    mats = matrix.build(records("recon.faulted", 31, 200) + testgen, FAMILIES, expected)
    errs = {t: {m: analysis.errors(o) for m, o in mats[t].outcomes.items()} for t in mats}
    point = {t: analysis.report(mats[t].outcomes, FAMILIES).primary.d_t for t in mats}
    cut = sum(v for v in point.values() if v is not None) / 2  # flags one family only
    monkeypatch.setattr(analysis, "differ_in_sign", lambda a, _b: a is not None and a > cut)
    body = result.analyse(mats, FAMILIES, seed=12, resamples=300)
    direct = analysis.verdict(errs, FAMILIES, seed=12, resamples=300)
    for t in mats:
        assert body["task_families"][t] == expected_family(mats[t], direct["families"][t])
    flags = [body["task_families"][t]["rate_sensitive"] for t in mats]
    assert sorted(flags) == [False, True]  # the two families differ in every checked value
    assert body["task_families"][g]["many_unparseable"] == ["qwen"]
    assert (body["passed"], body["underpowered"]) == (True, False)
    assert body["passed"] is direct["passed"]


def test_rs09_the_defaults_are_t2s_seed_and_resample_count() -> None:
    params = inspect.signature(result.analyse).parameters
    assert (params["seed"].default, params["resamples"].default) == (
        analysis.SEED, analysis.RESAMPLES)  # fmt: skip


def independent(family: str, seed: int, n: int) -> list[Record]:
    """Errors with no shared source: D_t near zero, so the family fails."""
    rng = np.random.default_rng(seed)
    return [Record(family, f"{family}:{i:03d}", m, "answer",
                   "wrong" if rng.random() < 0.3 else "correct")
            for m in FAMILIES for i in range(n)]  # fmt: skip


CASES: dict[str, tuple[Callable[[], list[Record]], int, bool | None, bool]] = {
    # name: (recon records, testgen items, T2 passed (None: as the analysis says), underpowered)
    "recon fails": (lambda: independent("recon.faulted", 41, 200), 170, False, False),
    "testgen small": (lambda: records("recon.faulted", 31, 200), 40, True, True),
    "recon small": (lambda: records("recon.faulted", 31, 40), 170, True, True),
    "recon at 159": (lambda: records("recon.faulted", 31, 159), 170, None, True),
    "recon at 160": (lambda: records("recon.faulted", 31, 160), 170, None, False),
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_rs10_the_overall_verdict_and_label_come_from_both_families(case: str) -> None:
    """Fable on #162: one family failing, or one underpowered, decides the body's verdict."""
    recon, g_n, passed, underpowered = CASES[case]
    recs = recon()
    r_n = len(recs) // len(FAMILIES)
    recs += records("testgen.mutant", 36, g_n)
    expected = {"recon.faulted": [f"recon.faulted:{i:03d}" for i in range(r_n)],
                "testgen.mutant": [f"testgen.mutant:{i:03d}" for i in range(g_n)]}  # fmt: skip
    mats = matrix.build(recs, FAMILIES, expected)
    body = result.analyse(mats, FAMILIES, seed=12, resamples=300)
    errs = {t: {m: analysis.errors(o) for m, o in mats[t].outcomes.items()} for t in mats}
    direct = analysis.verdict(errs, FAMILIES, seed=12, resamples=300)
    assert body["underpowered"] is underpowered
    if passed is not None:
        assert body["passed"] is passed
    assert (body["passed"], body["underpowered"]) == (direct["passed"], direct["underpowered"])
    for t in mats:
        got, want = body["task_families"][t]["bootstrap"], direct["families"][t]
        assert (got["passed"], got["underpowered"]) == (want["passed"], want["underpowered"])
