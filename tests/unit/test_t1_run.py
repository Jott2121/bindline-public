"""Tests for tools/t1/run.py (`docs/t1/adapter-design.md` T1-4), IDs TU-01..TU-10.

A throwaway clone layout and data root with synthetic tables; the runner guard and git are faked.
No real data root, key or sealed file is read. TU-01 rebuilds the result from the same tables with
`rows` and `scoring` and compares the receipt to it number by number (Fable on #128).
"""

import hashlib
import json
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from test_t1_rows import POST, PRE, month_row, stats_row
from tools.data import derived_export, gh_pull, t1_stats
from tools.t1 import dev, run

from bindline.frontier import model as frontier_model
from bindline.t1 import rows, scoring

REAL = Path(__file__).resolve().parents[2]
XKEY = "export-only-test-key-0123456789ab"
DEV_VALUES = dev.record_values(*dev.load(REAL / run.DEV))  # the committed dev files' values


def names(n: int) -> list[str]:
    return [f"acme/repo{i:03d}" for i in range(n)]  # the first ⌊0.3·n⌋ dev, the rest holdout


def typed(row: dict[str, str], name: str, ints: tuple[str, ...]) -> dict[str, Any]:
    out: dict[str, Any] = {"repo_key": name}
    for k, v in row.items():
        if k != "repo_hid":
            out[k] = int(v) if k in ints else (float(v) if v and k != "month" else v or None)
    return out


def tables(n: int) -> tuple[list[dict[str, Any]], ...]:
    ints, every = gh_pull.COUNT_COLUMNS, names(n)
    pre = [typed(month_row(r, m, i + j % 9), r, ints) for j, r in enumerate(every)
           for i, m in enumerate(PRE)]  # fmt: skip
    post = [typed(month_row(r, m, 6 + i + 3 * (j % 9)), r, ints) for j, r in enumerate(every)
            for i, m in enumerate(POST)]  # fmt: skip
    for j, r in enumerate(post):
        r["median_ttm_h_nobot"] = 5.0 + j % 17  # (b)'s y2 differs from the primary's
    for r in pre:
        if r["repo_key"] == every[-1]:  # no pre-window arrivals: the view's fallback s is used
            r.update(opened_human=0, opened_agent=0, opened_human_nobot=0)
    stats = [{**typed(stats_row(r), r, t1_stats.COUNTS), "carry_merged": 4 + j,
              "carry_from_extra": j % 3, "pre_ttm_median_h": 15.0 + 4 * (j % 11)}
             for j, r in enumerate(every)]  # fmt: skip
    return pre, post, stats


def data_root(tmp: Path, n: int = 100) -> Path:
    root, dev_n = tmp / "data", n * 3 // 10
    (root / "split").mkdir(parents=True)
    lines = ["repo,digest,rank,side"] + [f"{name},x,{i},{'dev' if i < dev_n else 'holdout'}"
                                         for i, name in enumerate(names(n))]  # fmt: skip
    blob = ("\n".join(lines) + "\n").encode()
    (root / "split" / "assignment.csv").write_bytes(blob)
    summary = {"assignment_sha256": hashlib.sha256(blob).hexdigest(), "n": n, "dev": dev_n,
               "holdout": n - dev_n}  # fmt: skip
    (root / "split" / "split.json").write_text(json.dumps(summary))
    schemas = (gh_pull.PANEL_SCHEMA, gh_pull.PANEL_SCHEMA, t1_stats.STATS_SCHEMA)
    for rel, table, schema in zip(run.TABLES, tables(n), schemas, strict=True):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(table, schema=schema), root / rel)
    return root


def clone(tmp: Path, monkeypatch: pytest.MonkeyPatch, data: Path, *, logged: bool = True,  # noqa: PLR0913
          on_main: bool = True, eligible: int | None = None) -> Path:  # fmt: skip
    """A throwaway clone: the T1 and frontier code, the committed dev files, an eligible list of
    the split's n, and a record with the dev files' values and the data root's pins."""
    root = tmp / "clone"
    for rel in ("src/bindline/frontier", "src/bindline/t1", "data-manifests/t1/dev"):
        shutil.copytree(REAL / rel, root / rel, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(REAL / "uv.lock", root / "uv.lock")
    n = json.loads((data / "split" / "split.json").read_text())["n"]
    rows_ = [f"{'0' * 63}{i % 10},5,," for i in range(n if eligible is None else eligible)]
    (root / run.ELIGIBLE).write_text(
        "repo_hid,step_passed,excluded_at,reason\n"
        + "\n".join([*rows_, "f" * 64 + ",1,step-2,fork"])
        + "\n"
    )
    pins = {rel: hashlib.sha256((data / rel).read_bytes()).hexdigest() for rel in run.PINNED}
    export = root / run.DEV / "summary.json"  # the clone's dev export came from this data root
    summary = json.loads(export.read_text())
    summary["inputs_sha256"] |= pins
    export.write_text(json.dumps(summary))
    manifest = root / run.DEV / "MANIFEST.sha256"
    lines = [ln if not ln.endswith("  summary.json") else
             f"{hashlib.sha256(export.read_bytes()).hexdigest()}  summary.json"
             for ln in manifest.read_text().splitlines()]  # fmt: skip
    manifest.write_text("\n".join(lines) + "\n")
    record = {"hashes": run.code_hashes(root), **DEV_VALUES, "inputs_sha256": pins}
    (root / run.RECORD).parent.mkdir(parents=True, exist_ok=True)
    blob = json.dumps(record).encode()
    (root / run.RECORD).write_bytes(blob)
    (root / "docs" / "adr").mkdir(parents=True)
    quoted = [hashlib.sha256(blob).hexdigest(), *record["hashes"].values()]
    text = "\n".join(quoted if logged else quoted[1:]) + "\n"
    (root / "docs" / "adr" / "0099-t1-unsealing.md").write_text(text)

    def fake_git(_root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
        code = 0 if on_main or args[0] != "merge-base" else 1
        return subprocess.CompletedProcess([], code, b"f" * 40)

    monkeypatch.setattr(run, "require_frozen", lambda _test, _root: "prereg-v1-a4")
    monkeypatch.setattr(run, "git", fake_git)
    monkeypatch.setenv("BINDLINE_EXPORT_KEY", XKEY)
    monkeypatch.setenv("BINDLINE_PULL_KEY", "p" * 32)
    return root


def setup(tmp: Path, monkeypatch: pytest.MonkeyPatch, n: int = 100, **kw: Any) -> tuple[Path, Path]:
    data = data_root(tmp, n)
    return clone(tmp, monkeypatch, data, **kw), data


def args(data: Path, tmp: Path) -> list[str]:
    return ["--data-root", str(data), "--out", str(tmp / "result")]


def expected(n: int = 100) -> dict[str, Any]:
    """The result rebuilt from the holdout rows alone, outside the runner."""
    holdout = set(names(n)[n * 3 // 10 :])
    pre, post, stats = ([r for r in t if r["repo_key"] in holdout] for t in tables(n))
    views: dict[str, tuple[Sequence[scoring.Repo], float, float]] = {
        v: (rows.repos(pre, post, stats, v, key="repo_key"), DEV_VALUES["p_a"],
            DEV_VALUES["fallback_s_hours"][v]) for v in rows.VIEWS}  # fmt: skip
    result: dict[str, Any] = json.loads(json.dumps(scoring.score(views), default=vars))
    return result


def test_tu01_the_receipt_is_the_holdout_scored_with_the_records_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, data = setup(tmp_path, monkeypatch)
    code = run.main(args(data, tmp_path), root)
    blob = (tmp_path / "result" / "t1-receipt.json").read_bytes()
    body, want = json.loads(blob), expected()
    assert code == (0 if want["passed"] else 1)
    assert ("PASS" if want["passed"] else "FAIL") in capsys.readouterr().out
    assert body["passed"] == want["passed"]
    assert body["capacity_proxy_not_excluded"] == want["capacity_proxy_not_excluded"]
    assert body["reviewer_only_null"] == want["reviewer_only_null"]
    for view in rows.VIEWS:
        for m in ("y1", "y2", "rel_y1", "rel_y2", "fallback_repositories"):
            assert body["views"][view][m] == want["views"][view][m]
    assert body["views"]["a"]["y2"] != body["views"]["primary"]["y2"]  # the views differ
    assert body["views"]["b"]["y2"] != body["views"]["primary"]["y2"]
    assert body["views"]["primary"]["fallback_repositories"] == 1
    errors, key, held = want["views"]["primary"]["errors"], XKEY.encode(), names(100)[30:]
    assert body["per_repository"] == sorted(
        ({"repo_hid": derived_export.repo_hid(key, r), "frontier_y1": errors[r]["frontier1"],
          "additive_y1": errors[r]["additive1"], "frontier_y2": errors[r]["frontier2"],
          "additive_y2": errors[r]["additive2"]} for r in held),
        key=lambda r: r["repo_hid"])  # fmt: skip
    assert (body["tag"], body["commit"]) == ("prereg-v1-a4", "f" * 40)
    assert body["uv_lock_sha256"] == hashlib.sha256((REAL / "uv.lock").read_bytes()).hexdigest()
    assert (body["n"], body["n_h"], body["holdout"], body["underpowered"]) == (100, 70, 70, False)
    extra, merged = sum(j % 3 for j in range(100)), sum(4 + j for j in range(100))
    assert body["carry_over"] == {"share": extra / merged, "merged": merged,
                                  "from_extra_month": extra, "repositories": 100,
                                  "scope": "every eligible repository"}  # fmt: skip
    assert (body["p_a"], body["fallback_s_hours"]) == (DEV_VALUES["p_a"],
                                                       DEV_VALUES["fallback_s_hours"])  # fmt: skip
    assert body["bootstrap"] == {"seed": 20261022, "resamples": 10_000,
                                 "interval": "percentiles 2.5 and 97.5, linear"}  # fmt: skip
    assert body["inputs_sha256"] == {rel: hashlib.sha256((data / rel).read_bytes()).hexdigest()
                                     for rel in ("split/assignment.csv", "split/split.json",
                                                 *run.TABLES)}  # fmt: skip
    assert body["a1"] == "not computed by this run"
    assert b"acme" not in blob  # no repository name leaves the Mac


@pytest.mark.parametrize("n", [30, 99, 100])
def test_tu02_k1_at_thirty_and_underpowered_below_a_hundred(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, n: int
) -> None:
    root, data = setup(tmp_path, monkeypatch, n)
    assert run.main(args(data, tmp_path), root) in (0, 1)  # 30 runs: only below 30 is cancelled
    body = json.loads((tmp_path / "result" / "t1-receipt.json").read_text())
    assert (body["underpowered"], body["n_h"]) == (n < 100, n - n * 3 // 10)


@pytest.mark.parametrize(
    "how", ["unlogged", "changed-code", "no-record", "off-main", "cancelled", "dev-values",
            "fallback", "unpinned", "superset", "other-pins", "imported",
            "imported-frontier"])  # fmt: skip
def test_tu03_without_the_unsealing_record_sealed_is_never_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    root, data = setup(tmp_path, monkeypatch, 29 if how == "cancelled" else 100,
                       logged=how != "unlogged", on_main=how != "off-main")  # fmt: skip
    record = json.loads((root / run.RECORD).read_text())
    if how == "changed-code":
        with (root / "src/bindline/t1/scoring.py").open("a") as handle:
            handle.write("# changed\n")
    elif how == "no-record":
        (root / run.RECORD).unlink()
    elif how in ("dev-values", "fallback", "unpinned", "superset", "other-pins"):
        pins = record["inputs_sha256"]  # each re-quoted in an ADR, but not the dev export's
        change: dict[str, Any] = {
            "dev-values": {"p_a": 0.35},
            "fallback": {"fallback_s_hours": record["fallback_s_hours"] | {"b": 1.0}},
            "unpinned": {"inputs_sha256": {}},
            "superset": {"inputs_sha256": pins | {"sealed/t1_stats.parquet": "0" * 64}},
            "other-pins": {"inputs_sha256": pins | {"split/split.json": "0" * 64}},
        }[how]
        record |= change
        blob = json.dumps(record).encode()
        (root / run.RECORD).write_bytes(blob)
        adr = root / "docs" / "adr" / "0099-t1-unsealing.md"
        adr.write_text(hashlib.sha256(blob).hexdigest() + "\n" + adr.read_text())
    elif how == "imported":  # the code that runs is not the code that was hashed
        other = tmp_path / "scoring.py"
        other.write_text((REAL / "src/bindline/t1/scoring.py").read_text() + "# other\n")
        monkeypatch.setattr(scoring, "__file__", str(other))
    elif how == "imported-frontier":  # a frontier beside the hashed one, imported instead
        other = tmp_path / "frontier" / "model.py"
        shutil.copytree(REAL / "src/bindline/frontier", other.parent,
                        ignore=shutil.ignore_patterns("__pycache__"))  # fmt: skip
        with other.open("a") as handle:
            handle.write("# other\n")
        monkeypatch.setattr(frontier_model, "__file__", str(other))
    for rel in run.TABLES:
        (data / rel).unlink()  # a read would fail with exit 2, not refuse with 4
    with pytest.raises(SystemExit) as refused:
        run.run(data, tmp_path / "result", root)
    assert refused.value.code == 4
    assert not (tmp_path / "result").exists()


def test_tu04_out_must_be_new_and_outside_the_data_root_and_any_git_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, data = setup(tmp_path, monkeypatch)
    (tmp_path / "other" / ".git").mkdir(parents=True)
    for out in (data / "result", root / "result", data, tmp_path / "other" / "result"):
        assert run.main(["--data-root", str(data), "--out", str(out)], root) == 2


def test_tu05_a_table_missing_a_holdout_repository_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, data = setup(tmp_path, monkeypatch)
    path = data / run.TABLES[2]
    kept = [r for r in pq.read_table(path).to_pylist() if r["repo_key"] != names(100)[-1]]
    pq.write_table(pa.Table.from_pylist(kept, schema=t1_stats.STATS_SCHEMA), path)
    assert run.main(args(data, tmp_path), root) == 2
    err = capsys.readouterr().err
    assert "exactly the holdout" in err
    assert "acme" not in err


def test_tu06_an_unexpected_error_is_exit_2_not_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, data = setup(tmp_path, monkeypatch)

    def broken(_views: object) -> dict[str, Any]:
        raise ZeroDivisionError

    monkeypatch.setattr(scoring, "score", broken)
    assert run.main(args(data, tmp_path), root) == 2
    assert "ZeroDivisionError" in capsys.readouterr().err


def test_tu07_a_read_that_returns_other_repositories_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, data = setup(tmp_path, monkeypatch)
    real = pq.read_table

    def unfiltered(path: Path, **kwargs: Any) -> pa.Table:
        kwargs.pop("filters", None)  # a reader whose filter fails open returns the dev rows too
        return real(path, **kwargs)

    monkeypatch.setattr(pq, "read_table", unfiltered)
    assert run.main(args(data, tmp_path), root) == 2
    assert not (tmp_path / "result").exists()


@pytest.mark.parametrize("how", ["split", "split-json", "panel", "eligible", "empty"])
def test_tu08_a_split_or_panel_other_than_the_pinned_ones_is_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], how: str
) -> None:
    """Fable, deep dive area 3, findings 2 and 10: a self-consistent but other split, panel or
    n is not scored, and an empty holdout is an error, not a FAIL."""
    n, more = (0 if how == "empty" else 100), (101 if how == "eligible" else None)
    root, data = setup(tmp_path, monkeypatch, n, eligible=more)
    if how == "split":
        assignment = data / "split" / "assignment.csv"
        assignment.write_text(assignment.read_text().replace("acme/repo000", "acme/repoXXX"))
        summary = json.loads((data / "split" / "split.json").read_text())
        summary["assignment_sha256"] = hashlib.sha256(assignment.read_bytes()).hexdigest()
        (data / "split" / "split.json").write_text(json.dumps(summary))
    elif how == "split-json":  # the assignment untouched, its summary re-serialised
        summary = json.loads((data / "split" / "split.json").read_text())
        (data / "split" / "split.json").write_text(json.dumps(summary, indent=2))
    elif how == "panel":
        with (data / run.TABLES[0]).open("ab") as handle:
            handle.write(b"\0")
    assert run.main(args(data, tmp_path), root) == 2
    assert not (tmp_path / "result").exists()
    err = capsys.readouterr().err
    want = {"split": "not the split", "split-json": "split.json is not the split",
            "panel": "not the panel", "eligible": "eligible list's n",
            "empty": "the holdout is empty"}  # fmt: skip
    assert want[how] in err


def test_tu09_a_pass_exits_0(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                             capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    root, data = setup(tmp_path, monkeypatch)
    real = scoring.score
    monkeypatch.setattr(scoring, "score", lambda views: real(views) | {"passed": True})
    assert run.main(args(data, tmp_path), root) == 0
    assert "T1 PASS" in capsys.readouterr().out


def test_tu10_the_record_writer_pins_the_split_and_panel_of_the_dev_export(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert dev.main(["--record", str(tmp_path / "unsealing.json")]) == 0
    capsys.readouterr()
    record = json.loads((tmp_path / "unsealing.json").read_text())
    summary = json.loads((REAL / run.DEV / "summary.json").read_text())
    assert record["inputs_sha256"] == {r: summary["inputs_sha256"][r] for r in run.PINNED}
    assert record["p_a"] == DEV_VALUES["p_a"]
    assert record["fallback_s_hours"] == DEV_VALUES["fallback_s_hours"]
    assert record["hashes"] == run.code_hashes(REAL) == run.imported_hashes()
