"""Tests for tools/t3/shock.py, IDs S-01..S-07 (prereg T3, T3(2); void 2).

No step-change shock is simulated here: T3 void 2 allows none but the nine calibration pools
before the buffer's hash is logged. The pipeline runs on fake runners; the step itself is
tested on the router alone; S-07's one Ciw run has no step (step 0) on development seed 906.
"""

import json
import math
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from tools.t3 import shock

from bindline.frontier import model


def test_s01_the_pools_and_seeds_are_t3s() -> None:
    assert len(shock.CALIBRATION) == 9
    assert {c for _, c in shock.CALIBRATION} == {3, 8, 21}
    assert len(shock.SCORING) == 12
    assert {s for s, _ in shock.SCORING} == {-0.15, -0.25, -0.35}
    assert not set(shock.CALIBRATION) & set(shock.SCORING)
    assert list(shock.SEEDS["calibration"]) == list(range(100, 130))
    assert list(shock.SEEDS["scoring"]) == list(range(200, 230))
    assert shock.lam(8) == pytest.approx(0.6 * 0.9 * 8)  # utilization 0.60 before the step
    pre, post, _ = shock.frontier(2, -0.35)
    assert post > pre > 0  # post-step utilization 0.6 * 0.9 / 0.55, about 0.98


def test_s02_the_router_steps_acceptance_down_at_the_step_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    router = shock.StepRouting(-0.2, 2000.0)
    assert router.rework(1999.9) == pytest.approx(0.1)
    assert router.rework(2000.0) == pytest.approx(0.3)  # acceptance 0.9 -> 0.7
    seen: list[list[float]] = []

    def choose(_nodes: list[int], probs: list[float]) -> int:
        seen.append(probs)
        return -1

    monkeypatch.setattr("ciw.random_choice", choose)
    router.simulation = SimpleNamespace(current_time=2500.0, nodes=["arrival", "node", "exit"])
    assert router.next_node(None) == "exit"
    assert seen == [pytest.approx([0.3, 0.7])]


def rows(c: int, step: float, seed: int) -> list[tuple[float, float]]:
    """Synthetic (arrival, wait): flat before the step, higher after, by pool and seed."""
    high = 1.0 + abs(step) * c / 10 + seed % 3 * 0.01
    return [(float(t), 0.5 if t < 2000 else high) for t in range(1000, 2500)]


def runner(c: int, step: float, seeds: object) -> list[tuple[list[tuple[float, float]], float]]:
    return [(rows(c, step, s), 3000.0) for s in seeds]  # type: ignore[attr-defined]


def test_s03_a_pool_reports_t3s_quantities_from_its_rows() -> None:
    result = shock.run_pool(-0.2, 8, range(100, 103), runner)
    assert result["observed_p90"] == pytest.approx(1.0 + 0.2 * 8 / 10 + 0.02)
    assert result["pre_step_p90"] == pytest.approx(0.5)
    assert result["window_customers"] == 3 * 500
    f_pre, f_post, w_post = shock.frontier(8, -0.2)
    assert (result["f_pre"], result["f_post"], result["post_mean_wait"]) == (f_pre, f_post, w_post)


def test_s04_the_fit_and_the_coverage_rule() -> None:
    fake = [{"f_pre": 1.0, "f_post": 1.0 + x, "observed_p90": 1.0 + 0.5 + 2.0 * x}
            for x in (0.0, 1.0, 2.0, 3.0)]  # fmt: skip
    assert shock.fit(fake) == pytest.approx((0.5, 2.0))
    hit = shock.covered({"f_pre": 1.0, "f_post": 2.0, "observed_p90": 3.0}, 0.5, 1.5)
    assert hit["buffer"] == pytest.approx(1.2 * (0.5 + 1.5))
    assert hit["covered"] is True  # 3.0 <= 3.4 <= 6.0
    low = shock.covered({"f_pre": 0.0, "f_post": 0.0, "observed_p90": 0.02}, 0.1, 0.0)
    assert (low["upper"], low["covered"]) == (pytest.approx(0.12), True)  # the 0.10 floor
    assert shock.covered({"f_pre": 0.0, "f_post": 0.0, "observed_p90": 1.0}, 0.0, 0.0)[
        "covered"] is False  # fmt: skip


def test_s05_rolling_means_give_time_to_reach_and_overshoot() -> None:
    climb = [(2000.0 + t, 2.0 if t < 100 else 1.0) for t in range(500)]
    out = shock.rolling(climb, 1.0)
    assert out["time_to_reach"] == 144  # first 50-unit window with at most 5 of the 2.0 waits
    assert out["overshoot"] == pytest.approx(2.0)
    assert shock.rolling([(2000.0 + t, 5.0) for t in range(500)], 1.0) == {
        "time_to_reach": None, "overshoot": None}  # fmt: skip


def root_with_frontier(tmp: Path) -> Path:
    from tools.t3.grid import frontier_hash  # noqa: PLC0415

    (tmp / "src" / "bindline" / "frontier").mkdir(parents=True)
    (tmp / "src" / "bindline" / "frontier" / "model.py").write_text("x = 1\n", "utf-8")
    (tmp / "docs" / "adr").mkdir(parents=True)
    (tmp / "docs" / "adr" / "0020-x.md").write_text(frontier_hash(tmp), "utf-8")
    (tmp / "uv.lock").write_text("lock", "utf-8")
    return tmp


def test_s06_calibration_runs_only_calibration_pools_and_scoring_waits_for_an_adr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = root_with_frontier(tmp_path)
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda _test: "tag")
    monkeypatch.setattr("bindline.prereg.manifest.git", lambda *_a: subprocess.CompletedProcess(
        [], 0, b"0" * 40))  # fmt: skip
    calls: list[tuple[int, float, list[int]]] = []

    def counting(
        c: int, step: float, seeds: object
    ) -> list[tuple[list[tuple[float, float]], float]]:
        calls.append((c, step, list(seeds)))  # type: ignore[call-overload]
        return runner(c, step, seeds)

    with pytest.raises(SystemExit) as early:
        shock.main(["score"], counting, root)  # no buffer yet: nothing runs
    assert early.value.code == 4
    assert calls == []
    assert shock.main(["calibrate"], counting, root) == 0
    assert sorted((s, c) for c, s, _ in calls) == sorted(shock.CALIBRATION)
    assert all(seeds == list(range(100, 130)) for _, _, seeds in calls)
    buffer = root / "data-manifests" / "t3" / "t32" / "buffer.json"
    fitted = json.loads(buffer.read_text())
    assert math.isfinite(fitted["a"])
    assert fitted["s"] == 1.2
    assert shock.main(["calibrate"], counting, root) == 4  # fitted once only
    calls.clear()
    with pytest.raises(SystemExit):
        shock.main(["score"], counting, root)  # buffer unlogged
    assert calls == []
    digest = __import__("hashlib").sha256(buffer.read_bytes()).hexdigest()
    (root / "docs" / "adr" / "0023-x.md").write_text(digest, "utf-8")
    assert shock.main(["score"], counting, root) in (0, 1)
    assert sorted((s, c) for c, s, _ in calls) == sorted(shock.SCORING)
    assert all(seeds == list(range(200, 230)) for _, _, seeds in calls)
    scored = json.loads(
        next((root / "data-manifests" / "t3" / "t32").glob("scoring-*")).read_text()
    )
    assert len(scored["results"]) == 12
    assert scored["buffer_sha256"] == digest
    assert scored["buffer_adr"] == "docs/adr/0023-x.md"
    assert scored["frontier_adr"] == "docs/adr/0020-x.md"
    assert len(scored["results"][0]["extensions"]) == 30
    assert shock.main(["sweep"], counting, root) == 2


def test_s07_with_no_step_the_window_matches_the_steady_state() -> None:
    """Step 0 is no shock (void 2): an off-grid c = 4 run on development seed 906."""
    rows_906, horizon = shock.replicate(4, 0.0, 906)
    assert horizon == 3000.0  # the first horizon cleared the window
    waits = [w for a, w in rows_906 if a >= 1000]
    pool = model.Pool(c=4, s=1.0, cv=1.0, lam_h=shock.lam(4), p_h=0.9)
    assert shock.p90(waits) == pytest.approx(model.p90_wait(pool), rel=0.25, abs=0.05)


def test_s08_a_window_that_never_clears_is_a_refusal_not_a_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fable m-4 on #118: the horizon cap exits 4 and writes no receipt."""
    root = root_with_frontier(tmp_path)
    monkeypatch.setattr("bindline.prereg.guard.require_frozen", lambda _test: "tag")
    monkeypatch.setattr("bindline.prereg.manifest.git", lambda *_a: subprocess.CompletedProcess(
        [], 0, b"0" * 40))  # fmt: skip

    def stuck(c: int, step: float, _seeds: object) -> list[tuple[list[tuple[float, float]], float]]:
        raise RuntimeError(f"pool c={c} step={step} seed=100: window not cleared")

    assert shock.main(["calibrate"], stuck, root) == 4
    assert not (root / "data-manifests").exists()
