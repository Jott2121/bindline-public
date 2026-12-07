"""Pre-registered tests for tools/data/t1_funnel.py (T1 eligibility, K1; plan §4.4; W1-40).

IDs K-01..K-09. Synthetic exports only, in `derived_export.py`'s format and keyed by `repo_hid`
under a throwaway key (A-0001 Change 3); no test reads `$BINDLINE_DATA`. K-08 builds from what
`derived_export.py write` itself writes.
"""

import csv
import json
from pathlib import Path
from typing import Any

import pytest
from test_derived_export import XKEY, root  # noqa: F401 - `root` is K-08's fixture
from tools.data import derived_export as de
from tools.data import licence_fetch
from tools.data import t1_funnel as tf

A_R = "2025-03"
PRE = [f"2024-{m:02d}" for m in range(9, 13)] + ["2025-01", "2025-02"]
REPOS = list(de.COLUMNS["repos.csv"])


def hid(name: str) -> str:
    return de.repo_hid(XKEY, name)


def job(name: str, phase: str = "prs", status: str = "done", **facts: Any) -> dict[str, Any]:
    spdx = facts.get("spdx", "MIT")
    licence = [spdx or "", facts.get("fork", 0), facts.get("archived", 0)]
    licence.append(facts.get("allowed", int(licence_fetch.allowed(spdx))))
    if phase == "licence" and status in ("gone", "failed"):
        licence = ["", "", "", ""]
    return dict(zip(REPOS, [hid(name), A_R, phase, status, *licence], strict=True))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, columns, lineterminator="\n", restval="0")
        writer.writeheader()
        writer.writerows(rows)


def export(
    tmp_path: Path, jobs: list[dict[str, Any]], activity: dict[str, tuple[int, int, int]]
) -> Path:
    """`activity[name] = (merged per month, months with a reviewer, agent PRs opened post)`."""
    out = tmp_path / "export"
    out.mkdir()
    panel, opened = [], []
    for name, (merged, reviewed, post) in activity.items():
        panel += [
            {"repo_hid": hid(name), "month": m, "merged": merged, "median_ttm_h": ""}
            | {"median_ttm_h_nobot": "", "reviewers_primary": int(i < reviewed)}
            for i, m in enumerate(PRE)
        ]
        opened.append({"repo_hid": hid(name), "opened_agent_post": post})
    tables = {"repos.csv": jobs, "panel_pre.csv": panel, "eligibility.csv": opened}
    for name, rows in tables.items():
        write_csv(out / name, rows, list(de.COLUMNS[name]))
    summary = {"exporter_sha256": "0" * 64, "inputs_sha256": dict.fromkeys(de.INPUTS, "0" * 64)}
    summary["rows"] = {name: len(rows) for name, rows in tables.items()}
    (out / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    remanifest(out)
    return out


def remanifest(out: Path) -> None:
    (out / de.MANIFEST).write_text(de._manifest(out), encoding="utf-8")


NAMES = ["a/unfetched-licence", "b/step-1", "c/step-2", "d/step-3", "e/step-3", "f/gone-prs"]
NAMES += ["g/unfetched-prs", "h/step-4", "i/step-5", "j/deviation-2", "k/ok", "l/ok"]
LABEL = {hid(n): n for n in NAMES}


def every_stage(tmp_path: Path) -> Path:
    """One candidate per funnel stage, named `<letter>/<expected stage or ok>`."""
    jobs = [
        job("a/unfetched-licence", "licence", "failed"),
        job("b/step-1", "licence", "gone"),
        job("c/step-2", "licence", "done", fork=1),
        job("d/step-3", "licence", "done", spdx="NOASSERTION"),
        job("e/step-3", "licence", "done", spdx=None),
        job("f/gone-prs", "prs", "gone"),
        job("g/unfetched-prs", "prs", "failed"),
        job("h/step-4", spdx="GPL-3.0-or-later"),
        job("i/step-5"),
        job("j/deviation-2"),
        job("k/ok", spdx="LGPL-2.1-only"),
        job("l/ok"),
    ]
    busy = (5, 6, 3)
    activity = {"h/step-4": (3, 6, 3), "i/step-5": (5, 6, 2), "j/deviation-2": busy}
    return export(tmp_path, jobs, {**activity, "k/ok": busy, "l/ok": busy})


def test_k01_every_candidate_lands_at_its_stage_and_the_csv_reproduces_the_funnel(
    tmp_path: Path,
) -> None:
    rows = tf.build(every_stage(tmp_path), {hid("j/deviation-2"): "mirror of another (reviewed)"})
    assert [LABEL[r.repo].split("/")[1] for r in rows] == [r.stage or "ok" for r in rows]
    assert [r.repo for r in rows] == sorted(LABEL)
    by_name = sorted(rows, key=lambda r: LABEL[r.repo])
    assert "".join(r.cells()[1] for r in by_name) == "001223334555"
    out = tmp_path / "eligible_repos.csv"
    tf.write(rows, out)
    assert tf.load(out) == rows
    text = out.read_text(encoding="utf-8")
    assert text.startswith("repo_hid,step_passed,excluded_at,reason\n")
    assert "/" not in text  # no owner/name (A-0001 line 63)
    assert not [s for s in ("MIT", "NOASSERTION", "GPL", "none") if s in text]  # no SPDX id
    assert {r.reason for r in rows if r.stage == "step-3"} == {tf.LICENCE}  # A-0003
    (old := tmp_path / "old.csv").write_text(text.replace("repo_hid,", "repo_hid,spdx,", 1))
    with pytest.raises(tf.FailClosedError, match="header"):  # the format with a licence column
        tf.load(old)
    lines = tf.funnel(rows)
    assert "step-3: 2 removed, 7 remain" in lines
    assert lines[-1] == "K1: n = 2, dev 0, holdout n_h = 2; T1 cancelled"


@pytest.mark.parametrize(
    ("merged", "reviewed", "post", "stage"),
    [(3, 6, 3, "step-4"), (4, 6, 3, ""), (5, 3, 3, "step-4"), (5, 4, 3, ""), (5, 6, 2, "step-5")],
)
def test_k02_steps_4_and_5_cut_at_t1s_thresholds(
    tmp_path: Path, merged: int, reviewed: int, post: int, stage: str
) -> None:
    rows = tf.build(export(tmp_path, [job("o/r")], {"o/r": (merged, reviewed, post)}), {})
    assert rows[0].stage == stage  # 4 a month over 6 months is 24 merged; 3 is 18 (< 20)


@pytest.mark.parametrize(
    ("jobs", "activity", "exclusions", "message"),
    [
        ([job("o/r", status="running")], {}, {}, "not finished"),
        ([job("o/r", allowed=0)], {"o/r": (5, 6, 3)}, {}, "allowlist flag"),
        ([job("o/r", "licence", "done")], {}, {}, "contradicts"),
        ([job("o/r")], {}, {}, "six pre-window months"),
        ([job("o/r", "licence", "gone")], {}, {"o/r": "dup"}, "excluded twice"),
        ([job("o/r")], {"o/r": (5, 6, 3)}, {"x/y": "unknown"}, "not candidates"),
        ([job("o/r"), job("o/r")], {"o/r": (5, 6, 3)}, {}, "repos.csv repeats"),
        ([job("o/r", "licence", "gone")], {"o/r": (5, 6, 3)}, {}, "without a done job"),
    ],
)
def test_k03_inconsistent_or_unfinished_inputs_fail_closed(
    tmp_path: Path, jobs: Any, activity: Any, exclusions: dict[str, str], message: str
) -> None:
    with pytest.raises(tf.FailClosedError, match=message):
        tf.build(export(tmp_path, jobs, activity), {hid(k): v for k, v in exclusions.items()})


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("tamper", "MANIFEST.sha256 does not match"),
        ("repo_key", "header"),  # the funnel's old input format: refused, not read
        ("owner/name", "do not fit"),
        ("extra file", "not exactly the export's files"),
        ("panel twice", "panel_pre.csv repeats"),
    ],
)
def test_k04_an_export_not_as_derived_export_writes_it_fails_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: str, message: str
) -> None:
    out = export(tmp_path, [job("o/r")], {"o/r": (5, 6, 3)})
    target = out / ("panel_pre.csv" if change == "panel twice" else "eligibility.csv")
    text = target.read_text(encoding="utf-8")
    if change == "tamper":
        target.write_text(text.replace(",3\n", ",9\n"), encoding="utf-8")
    else:
        new = {
            "repo_key": text.replace("repo_hid,", "repo_key,"),
            "owner/name": text.replace(hid("o/r"), "o/r"),
            "panel twice": text + text.splitlines()[1] + "\n",
        }
        target.write_text(new.get(change, text), encoding="utf-8")
        remanifest(out)
        if change == "extra file":
            (out / ".DS_Store").write_bytes(b"")
    assert tf.main(["build", str(out), "--out", str(tmp_path / "e.csv")]) == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "e.csv").exists()


@pytest.mark.parametrize(
    ("n", "tail"),
    [
        (29, "dev 8, holdout n_h = 21; T1 cancelled"),
        (30, "dev 9, holdout n_h = 21; T1 underpowered"),
        (99, "dev 29, holdout n_h = 70; T1 underpowered"),
        (100, "dev 30, holdout n_h = 70; T1 no label"),
    ],
)
def test_k05_k1_labels_and_floor_of_three_tenths(n: int, tail: str) -> None:
    rows = [tf.Row(hid(f"o/r{i}"), "", "") for i in range(n)]
    assert tf.funnel(rows)[-1] == f"K1: n = {n}, {tail}"


def test_k06_the_agent_mix_refuses_because_it_needs_the_export_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "eligible_repos.csv"
    tf.write([tf.Row(hid("o/r"), "", "")], out)
    assert tf.main(["count", str(out), "--aidev", str(tmp_path / "all_pull_request.parquet")]) == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "t1_keyed.py agent-mix" in captured.err


def test_k07_cli_builds_then_counts_and_fails_closed_with_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "eligible_repos.csv"
    assert tf.main(["build", str(every_stage(tmp_path)), "--out", str(out)]) == 0
    built = capsys.readouterr().out
    assert tf.main(["count", str(out)]) == 0
    assert capsys.readouterr().out == built
    out.write_text(out.read_text(encoding="utf-8").replace(",step-1,", ",step-9,"))
    assert tf.main(["count", str(out)]) == 2
    assert "step-9" in capsys.readouterr().err


def test_k08_builds_from_what_derived_export_writes(root: Path, tmp_path: Path) -> None:  # noqa: F811
    out = tmp_path / "export"
    de.write(root, out, XKEY)
    rows = {r.repo: r.stage for r in tf.build(out, {})}
    assert rows == {
        hid("acme/widgets"): "step-4",  # 3 merged a month is 18 in the pre-window (< 20)
        hid("acme/gadgets"): "step-3",
        hid("alice/tool"): "unfetched-licence",
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("repo_hid,reason\no/r,mirror\n", "not keyed by a 64-hex repo_hid"),
        (f"repo_hid,reason\n{hid('o/r')},mirror of o/s\n", "reasons do not match"),
        (f"repo_hid,reason\n{hid('o/r')},a\n{hid('o/r')},b\n", "exclusions repeats"),
        ("repo,reason\no/r,mirror\n", "lacks columns"),
    ],
)
def test_k09_exclusions_and_the_written_list_carry_repo_hid_only(
    tmp_path: Path, text: str, message: str
) -> None:
    path = tmp_path / "exclusions.csv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(tf.FailClosedError, match=message):
        tf.read_exclusions(path)
    with pytest.raises(tf.FailClosedError, match="repo_hid only"):
        tf.write([tf.Row("o/r", "", "")], tmp_path / "eligible_repos.csv")
    assert not (tmp_path / "eligible_repos.csv").exists()
