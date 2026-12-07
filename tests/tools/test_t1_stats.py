"""Tests for tools/data/t1_stats.py (`docs/t1/adapter-design.md` T1-1), IDs TS-01..TS-06.

Synthetic data only: test_gh_pull.py's fake GitHub serves `rich_repo` (o/r1, dev) and a second
repository (o/r2, holdout), `gh_pull.derive` builds the panel, and a hand-written `split/` sides
them. Every expected count below is worked from `rich_repo`'s PRs (adoption 2025-03, pre-window
2024-09 to 2025-02, extra month 2024-08; PR 4 is an AIDev agent row, agent-x a listed login).
"""

import hashlib
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from test_gh_pull import KEY, LOGINS, FakeClock, FakeGitHub, FakePR, FakeRepo, cand, rich_repo
from tools.data import gh_pull as gp
from tools.data import t1_stats as t1s

LOGINS_SHA = "0" * 64


@pytest.fixture
def root(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    other = FakeRepo(prs=[FakePR(1, "2025-01-10T00:00:00Z", merged="2025-01-12T00:00:00Z")])
    gp.init(data, "pull-1", [cand("o/r1"), cand("o/r2")])
    gp.run(data, FakeGitHub({"o/r1": rich_repo(), "o/r2": other}), FakeClock().clock())
    gp.derive(data, KEY, {("o/r1", 4)}, {"agent-x"}, LOGINS_SHA)
    blob = b"repo,digest,rank,side\no/r1,aa,1,dev\no/r2,bb,2,holdout\n"
    (data / "split").mkdir()
    (data / "split" / "assignment.csv").write_bytes(blob)
    summary = {"assignment_sha256": hashlib.sha256(blob).hexdigest()}
    (data / "split" / "split.json").write_text(json.dumps(summary))
    return data


def run(root: Path, logins_sha: str | None = LOGINS_SHA) -> dict[str, object]:
    return t1s.derive(root, {("o/r1", 4)}, {"agent-x"}, logins_sha)


def test_ts01_the_statistics_count_prs_by_the_month_they_were_created(root: Path) -> None:
    done = run(root)
    assert (done["repositories"], done["dev"]) == (2, 1)
    rows = {r["repo_key"]: r for r in pq.read_table(root / t1s.SEALED).to_pylist()}
    assert rows["o/r1"] == {
        "repo_key": "o/r1",
        "pre_h_created": 4,  # PRs 1, 2, 10, 11; 3 is agent-x's and 4 opens nothing in A's place
        "pre_h_merged": 3,  # 1, 2 and 10
        "pre_h_created_nobot": 3,  # renovate[bot]'s PR 2 dropped
        "pre_h_merged_nobot": 2,
        "carry_merged": 1,  # PR 6, merged 2024-09-01 ...
        "carry_from_extra": 1,  # ... and created in the extra month 2024-08
        "post_a_created": 1,  # PR 8 (2025-04); PR 9 is in a_r, PR 4 was created before it
        "post_a_merged": 0,
        "pre_ttm_median_h": 36.0,  # merges in the pre-window: 24, 48, 528 and 24 hours
        "pre_ttm_median_h_nobot": 24.0,
    }
    assert rows["o/r2"]["pre_h_created"] == rows["o/r2"]["pre_h_merged"] == 1
    released = pq.read_table(root / t1s.RELEASED).to_pylist()
    assert released == [rows["o/r1"]]  # the dev row only


def test_ts02_derive_runs_once_and_leaves_the_sealed_table_as_written(root: Path) -> None:
    run(root)
    before = (root / t1s.SEALED).read_bytes()
    with pytest.raises(t1s.FailClosedError, match="derived once"):
        run(root)
    assert (root / t1s.SEALED).read_bytes() == before


@pytest.mark.parametrize("how", ["logins", "no-logins", "assignment", "job", "panel"])
def test_ts03_a_mismatched_input_writes_nothing(root: Path, how: str) -> None:
    if how == "assignment":
        (root / "split" / "assignment.csv").write_bytes(b"repo,digest,rank,side\no/r1,aa,1,dev\n")
    elif how == "job":
        blob = b"repo,digest,rank,side\no/r1,aa,1,dev\no/r9,cc,3,holdout\n"
        (root / "split" / "assignment.csv").write_bytes(blob)
        sha = {"assignment_sha256": hashlib.sha256(blob).hexdigest()}
        (root / "split" / "split.json").write_text(json.dumps(sha))
    elif how == "panel":
        path = root / t1s.PANEL
        rows = pq.read_table(path).to_pylist()
        rows[0]["merged"] += 1
        pq.write_table(pa.Table.from_pylist(rows, schema=gp.PANEL_SCHEMA), path)
    with pytest.raises(t1s.FailClosedError):
        run(root, {"logins": "1" * 64, "no-logins": None}.get(how, LOGINS_SHA))
    assert not (root / t1s.SEALED).exists()
    assert not (root / t1s.RELEASED).exists()


def test_ts04_no_login_reaches_either_table(root: Path) -> None:
    run(root)
    for rel in (t1s.SEALED, t1s.RELEASED):
        blob = (root / rel).read_bytes()
        cells = json.dumps(pq.read_table(root / rel).to_pylist())
        for login in [*LOGINS, "ci-helper", "ghost"]:
            assert login.encode() not in blob
            assert login not in cells


def test_ts05_the_cli_fails_closed_without_a_data_root(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("BINDLINE_DATA", raising=False)
    assert t1s.main(["derive"]) == 2
    assert "BINDLINE_DATA" in capsys.readouterr().err


def test_ts06_a_changed_raw_page_refuses_without_naming_the_repository(root: Path) -> None:
    page = sorted((root / "github").rglob("*.json.gz"))[-1]
    page.write_bytes(page.read_bytes() + b"x")
    with pytest.raises(gp.FailClosedError, match="sha256 mismatch for page") as refused:
        run(root)
    assert "o/r" not in str(refused.value)
    assert not (root / t1s.SEALED).exists()
    assert not list((root / "sealed").glob("*.tmp"))
