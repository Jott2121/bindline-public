"""Tests for tools/t1/dev.py (`docs/t1/adapter-design.md` T1-5 step 3), IDs TD-01..TD-06.

Synthetic dev files only: the real ones come from Jeff's Mac.
"""

import csv
import hashlib
import json
from pathlib import Path

import pytest
from test_t1_rows import POST, PRE, month_row, stats_row
from tools.t1 import dev

from bindline.frontier import model
from bindline.t1 import adapter, rows, scoring

KEYS = [hashlib.sha256(b"%d" % i).hexdigest() for i in range(6)]


def varied(j: int, row: dict[str, str], *, post: bool) -> dict[str, str]:
    """Repository j: more PRs, a longer median and, for j = 5, a crush of post-window PRs."""
    humans = int(row["opened_human"]) + 6 * j + (900 if post and j == 5 else 0)
    return {**row, "opened_human": str(humans)}


def tables() -> dict[str, list[dict[str, str]]]:
    return {
        "panel_pre_dev.csv": [varied(j, month_row(k, m, i), post=False)
                              for j, k in enumerate(KEYS) for i, m in enumerate(PRE)],
        "panel_dev_post.csv": [varied(j, month_row(k, m, 6 + i), post=True)
                               for j, k in enumerate(KEYS) for i, m in enumerate(POST)],
        "t1_stats_dev.csv": [{**stats_row(k), "pre_ttm_median_h": f"{6 + 30 * j}.0000",
                              "pre_ttm_median_h_nobot": f"{5 + 25 * j}.0000"}
                             for j, k in enumerate(KEYS)],
    }  # fmt: skip


def dev_dir(tmp: Path) -> Path:
    tables_ = tables()
    for name, table in tables_.items():
        with (tmp / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
    (tmp / "summary.json").write_text("{}\n", encoding="utf-8")
    names = [*tables_, "summary.json"]
    lines = [f"{hashlib.sha256((tmp / n).read_bytes()).hexdigest()}  {n}\n" for n in names]
    (tmp / "MANIFEST.sha256").write_text("".join(lines), encoding="utf-8")
    return tmp


def test_td01_the_dry_run_reports_aggregates_per_view(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "report.json"
    assert dev.main(["--dev", str(dev_dir(tmp_path)), "--out", str(out)]) == 0
    report = json.loads(out.read_text())
    assert report == json.loads(capsys.readouterr().out)
    assert report["p_a"] == pytest.approx(0.4)
    assert set(report["views"]) == {"primary", "a", "b"}
    primary = report["views"]["primary"]
    assert (primary["repositories"], primary["fitted"], primary["post_months"]) == (6, 6, 12)
    assert 0 < primary["rho_pre"]["min"] <= primary["rho_pre"]["max"] < 1
    t = tables()  # the expected numbers, worked here from the adapter and scoring directly
    for view in ("primary", "a", "b"):
        repos = rows.repos(t["panel_pre_dev.csv"], t["panel_dev_post.csv"], t["t1_stats_dev.csv"],
                           view)  # fmt: skip
        fits = [scoring.fitted_s(r, 0.4) for r in repos]
        assert len(set(fits)) == len(fits)  # the repositories really differ
        got = report["views"][view]
        assert got["fallback_s_hours"] == adapter.dev_fallback(fits)
        rho = [model.utilization(adapter.pre_pool(r.pre, s, scoring.p_h(r), 0.4))
               for r, s in zip(repos, fits, strict=True) if s is not None]  # fmt: skip
        assert got["rho_pre_at_least_0.9"] == sum(x >= dev.NEAR for x in rho)
        assert got["rho_pre"]["max"] == pytest.approx(max(rho))
        used = [got["fallback_s_hours"] if s is None else s for s in fits]
        full = sum(model.utilization(adapter.pool(m, s, scoring.p_h(r), 0.4)) >= 1
                   for r, s in zip(repos, used, strict=True) for m in r.post)  # fmt: skip
        assert got["post_months_at_or_past_capacity"] == full
    assert report["views"]["primary"]["post_months_at_or_past_capacity"] >= 2  # repository 5
    assert set(report["development_only"]["b"]) == {"y1", "y2"}
    assert not any(k in out.read_text() for k in KEYS)  # aggregates only, no repository


def test_td02_a_file_that_does_not_match_its_manifest_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = dev_dir(tmp_path)
    with (directory / "t1_stats_dev.csv").open("a", encoding="utf-8") as handle:
        handle.write("x\n")
    assert dev.main(["--dev", str(directory)]) == 2
    assert "does not match MANIFEST" in capsys.readouterr().err


def test_td03_a_manifest_that_omits_a_table_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = dev_dir(tmp_path)
    manifest = directory / "MANIFEST.sha256"
    kept = [line for line in manifest.read_text().splitlines() if "t1_stats" not in line]
    manifest.write_text("\n".join(kept) + "\n")
    assert dev.main(["--dev", str(directory)]) == 2
    assert "does not list" in capsys.readouterr().err


def test_td04_the_near_capacity_count_includes_its_threshold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    t = tables()
    repos = rows.repos(t["panel_pre_dev.csv"], t["panel_dev_post.csv"], t["t1_stats_dev.csv"],
                       "primary")  # fmt: skip
    rho = sorted(model.utilization(adapter.pre_pool(r.pre, s, scoring.p_h(r), 0.4))
                 for r in repos if (s := scoring.fitted_s(r, 0.4)) is not None)  # fmt: skip
    monkeypatch.setattr(dev, "NEAR", rho[3])  # a threshold equal to one repository's rho_pre
    report = dev.dry_run(t["panel_pre_dev.csv"], t["panel_dev_post.csv"], t["t1_stats_dev.csv"])
    assert report["views"]["primary"]["rho_pre_at_least_0.9"] == len(rho) - 3


def test_td05_an_unfitted_repository_uses_the_fallback_in_the_capacity_count() -> None:
    t = tables()
    idle = KEYS[0]  # no pre-window arrivals: no fit (T1-2 item 4)
    quiet = {"opened_human": "0", "opened_agent": "0"}
    t["panel_pre_dev.csv"] = [{**r, **quiet} if r["repo_hid"] == idle else r
                              for r in t["panel_pre_dev.csv"]]  # fmt: skip
    report = dev.dry_run(t["panel_pre_dev.csv"], t["panel_dev_post.csv"], t["t1_stats_dev.csv"])
    got = report["views"]["primary"]
    assert (got["repositories"], got["fitted"]) == (6, 5)
    repos = rows.repos(t["panel_pre_dev.csv"], t["panel_dev_post.csv"], t["t1_stats_dev.csv"],
                       "primary")  # fmt: skip
    fits = [scoring.fitted_s(r, 0.4) for r in repos]
    assert fits.count(None) == 1
    used = [got["fallback_s_hours"] if s is None else s for s in fits]
    full = sum(model.utilization(adapter.pool(m, s, scoring.p_h(r), 0.4)) >= 1
               for r, s in zip(repos, used, strict=True) for m in r.post)  # fmt: skip
    assert got["post_months_at_or_past_capacity"] == full


@pytest.mark.parametrize("how", ["tampered", "unlisted"])
def test_td06_summary_json_must_be_listed_and_match(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], how: str
) -> None:
    """Fable on #138, N1 and N2: the runner reads the record's pins from summary.json."""
    directory = dev_dir(tmp_path)
    (directory / "summary.json").write_text('{"inputs_sha256": {}}\n', encoding="utf-8")
    if how == "unlisted":
        manifest = directory / "MANIFEST.sha256"
        kept = [ln for ln in manifest.read_text().splitlines() if "summary.json" not in ln]
        manifest.write_text("\n".join(kept) + "\n")
    assert dev.main(["--dev", str(directory)]) == 2
    err = capsys.readouterr().err
    assert ("does not match MANIFEST" if how == "tampered" else "does not list") in err
