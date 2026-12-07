"""Pre-registered tests for tools/data/t1_split.py (T1 split and sealing; W1-40), IDs B-01..B-08.

Synthetic data and throwaway keys only; "signed" tests need `ssh-keygen`."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from prereg_repo import commit, git, keypair, make_repo, tag, write
from tools.data import gh_pull, t1_funnel
from tools.data import t1_split as ts

SALT = "a3f666d6d9bc289fef2a9773a6508538db18b803"
ADR = "docs/adr/0099-split.md"


def eligible(n: int, named: int = 0) -> list[t1_funnel.Row]:
    rows = [t1_funnel.Row(f"o/r{i:03d}", "", "") for i in range(n)]
    return rows + [t1_funnel.Row(f"x/d{i}", "deviation-2", "why") for i in range(named)]


def hids(n: int) -> list[t1_funnel.Row]:
    """n eligible rows keyed by a 64-hex stand-in for repo_hid, as `t1_funnel.py build` writes."""
    return [t1_funnel.Row(hashlib.sha256(b"%d" % i).hexdigest(), "", "") for i in range(n)]


def adr_0010(repo: Path, salt: str) -> None:
    write(repo, {ts.ADR_0010: f"| Field | Value |\n| Commit C, the T1 split salt | `{salt}` |\n"})


def test_b01_rank_is_sha256_of_name_colon_salt_and_dev_is_the_first_floor_three_tenths() -> None:
    names = [r.repo for r in eligible(31)]
    ranked = ts.rank(reversed(names), SALT)
    assert ranked[0][0] == min(hashlib.sha256(f"{n}:{SALT}".encode()).hexdigest() for n in names)
    assert ranked == ts.rank(names, SALT) == sorted(ranked)
    assert ranked != ts.rank(names, "0" * 40)
    assert [ts.dev_count(n) for n in (30, 31, 33, 34, 100)] == [9, 9, 9, 10, 30]


def test_b02_signed_tag_or_matching_explicit_salt_resolves_and_anything_else_refuses(
    tmp_path: Path,
) -> None:
    key = keypair(tmp_path, "op")
    repo = make_repo(tmp_path, key)
    adr_0010(repo, SALT)
    commit(repo, "adr-0010")
    with pytest.raises(ts.FailClosedError, match="missing or does not verify"):
        ts.resolve_salt(repo, None)
    absent = "explicit --salt, tag prereg-v1 absent in this clone"
    assert ts.resolve_salt(repo, SALT) == (SALT, absent)
    tag(repo, "prereg-v1", key)
    head = git(repo, "rev-parse", "HEAD").strip()
    with pytest.raises(ts.FailClosedError, match="differs from ADR-0010"):
        ts.resolve_salt(repo, None)
    adr_0010(repo, head)
    with pytest.raises(ts.FailClosedError, match="differs from HEAD"):  # ADR-0010 is read at HEAD
        ts.resolve_salt(repo, None)
    commit(repo, "adr-0010")
    assert ts.resolve_salt(repo, None) == (head, "tag prereg-v1, verified")
    assert ts.resolve_salt(repo, head)[1] == "explicit --salt, equals tag prereg-v1, verified"
    for bad in (SALT, head.upper(), head[:12]):
        with pytest.raises(ts.FailClosedError, match="40 lower-case hex"):
            ts.resolve_salt(repo, bad)
    git(repo, "tag", "-d", "prereg-v1")
    git(repo, "tag", "-a", "prereg-v1", "-m", "unsigned", head)  # annotated but unsigned
    with pytest.raises(ts.FailClosedError, match="does not verify"):
        ts.resolve_salt(repo, None)
    with pytest.raises(ts.FailClosedError, match="--tag-unverified"):
        ts.resolve_salt(repo, head)
    source = ts.resolve_salt(repo, head, unverified=True)[1]
    assert source == "explicit --salt, equals tag prereg-v1, not verified (--tag-unverified)"


def test_b03_the_split_adr_must_be_committed_and_quote_all_three_hashes(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    write(repo, {rel: f"{rel}\n" for rel in ts.HASHED})
    t1_funnel.write(hids(30), repo / "eligible_repos.csv")
    digests = [hashlib.sha256((repo / p).read_bytes()).hexdigest() for p in ts.HASHED]
    csv_digest = hashlib.sha256((repo / "eligible_repos.csv").read_bytes()).hexdigest()
    write(repo, {ADR: f"{csv_digest}\n{digests[0]}\n"})
    with pytest.raises(ts.FailClosedError, match="not committed"):
        ts.check_split_adr(repo, ADR, repo / "eligible_repos.csv")
    commit(repo, "adr")
    with pytest.raises(ts.FailClosedError, match="agent_logins"):
        ts.check_split_adr(repo, ADR, repo / "eligible_repos.csv")
    write(repo, {ADR: f"{csv_digest}\n{digests[0]}\n{digests[1]}\n"})
    commit(repo, "adr")
    assert len(ts.check_split_adr(repo, ADR, repo / "eligible_repos.csv")) == 3


def test_b04_draw_writes_split_once_refuses_a_cancelled_t1_and_reports_deviation_2(
    tmp_path: Path,
) -> None:
    with pytest.raises(ts.FailClosedError, match="cancelled"):
        ts.draw(tmp_path, eligible(29), SALT, {})
    done = ts.draw(tmp_path, eligible(40, named=2), SALT, {"split_adr": ADR})
    assert (done["n"], done["dev"], done["holdout"]) == (40, 12, 28)
    lines = (tmp_path / "split" / "assignment.csv").read_text().splitlines()
    assert lines[0] == "repo,digest,rank,side"
    assert [line.rsplit(",", 1)[1] for line in lines[1:]] == ["dev"] * 12 + ["holdout"] * 28
    assert [line.split(",")[0] for line in lines[1:]] == [
        n for _, n in ts.rank([r.repo for r in eligible(40)], SALT)
    ]
    alone = [n for _, n in ts.rank([*(r.repo for r in eligible(40)), "x/d0"], SALT)]
    side = "dev" if alone.index("x/d0") < 12 else "holdout"  # floor(0.3 * 41) = 12
    assert done["deviation_2"][0].startswith(f"x/d0: {side} if restored alone, ")
    assert done["deviation_2"][1].startswith("x/d1: ")
    assert json.loads((tmp_path / "split" / "split.json").read_text())["split_adr"] == ADR
    with pytest.raises(ts.FailClosedError, match="drawn once"):
        ts.draw(tmp_path, eligible(40), SALT, {})


def sealed_table(root: Path, keys: list[str]) -> None:
    base: dict[str, Any] = dict.fromkeys(gh_pull.COUNT_COLUMNS, 0)
    base |= {"median_ttm_h": 1.5, "median_ttm_h_nobot": 1.5}
    rows = [{**base, "repo_key": k, "month": m} for k in keys for m in ("2025-03", "2025-04")]
    (root / "sealed").mkdir()
    pq.write_table(pa.Table.from_pylist(rows, schema=gh_pull.PANEL_SCHEMA), root / ts.SEALED)


def test_b05_release_dev_copies_only_dev_rows_and_leaves_sealed_byte_identical(
    tmp_path: Path,
) -> None:
    rows = eligible(30)
    sealed_table(tmp_path, [r.repo for r in rows])
    before = (tmp_path / ts.SEALED).read_bytes()
    ts.draw(tmp_path, rows, SALT, {})
    dev = {n for _, n in ts.rank([r.repo for r in rows], SALT)[:9]}
    assert ts.release_dev(tmp_path)[:2] == (18, 9)
    released = pq.read_table(tmp_path / ts.RELEASED)
    assert set(released.column("repo_key").to_pylist()) == dev
    assert (tmp_path / ts.SEALED).read_bytes() == before
    with pytest.raises(ts.FailClosedError, match="already released"):
        ts.release_dev(tmp_path)


def test_b06_release_dev_fails_closed_on_a_changed_split_or_a_missing_dev_repo(
    tmp_path: Path,
) -> None:
    rows = eligible(30)
    first_dev = ts.rank([r.repo for r in rows], SALT)[0][1]
    sealed_table(tmp_path, [r.repo for r in rows if r.repo != first_dev])
    ts.draw(tmp_path, rows, SALT, {})
    with pytest.raises(ts.FailClosedError, match="no row"):
        ts.release_dev(tmp_path)
    assignment = tmp_path / "split" / "assignment.csv"
    assignment.write_text(assignment.read_text().replace("holdout", "dev", 1))
    assert ts.main(["--data-root", str(tmp_path), "release-dev"]) == 2
    assert not (tmp_path / ts.RELEASED).exists()


def test_b07_release_dev_writes_nothing_if_a_non_dev_row_comes_back_or_sealed_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = eligible(30)
    sealed_table(tmp_path, [r.repo for r in rows])
    ts.draw(tmp_path, rows, SALT, {})
    read, write_table = pq.read_table, pq.write_table
    monkeypatch.setattr(pq, "read_table", lambda path, **_: read(path))  # a filter failing open
    with pytest.raises(ts.FailClosedError, match="21 non-dev"):
        ts.release_dev(tmp_path)
    monkeypatch.setattr(pq, "read_table", read)

    def write_and_touch(table: pa.Table, where: Path) -> None:
        write_table(table, where)
        (tmp_path / ts.SEALED).write_bytes(b"changed")

    monkeypatch.setattr(pq, "write_table", write_and_touch)
    with pytest.raises(ts.FailClosedError, match="changed during the release"):
        ts.release_dev(tmp_path)
    assert not list((tmp_path / "derived").iterdir())


def test_b08_draw_needs_derive_to_have_used_the_committed_logins_and_records_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path)
    write(repo, {rel: f"{rel}\n" for rel in ts.HASHED})
    adr_0010(repo, SALT)
    t1_funnel.write(hids(30), repo / "eligible.csv")
    quoted = [
        hashlib.sha256((repo / p).read_bytes()).hexdigest() for p in (*ts.HASHED, "eligible.csv")
    ]
    write(repo, {ADR: "\n".join(quoted) + "\n"})
    commit(repo, "split adr")
    monkeypatch.setattr(ts, "REPO", repo)
    data = tmp_path / "data"
    args = ["--data-root", str(data), "draw", "--split-adr", ADR, "--salt", SALT]
    args += ["--eligible", str(repo / "eligible.csv")]
    for used in (None, quoted[0]):  # derive ran without the list, or with another one
        write(data, {gh_pull.DERIVE_MANIFEST: json.dumps({"agent_logins_sha256": used})})
        assert ts.main(args) == 2
        assert "run gh_pull.py derive again" in capsys.readouterr().err
    write(data, {gh_pull.DERIVE_MANIFEST: json.dumps({"agent_logins_sha256": quoted[1]})})
    assert ts.main(args) == 2  # repo_hid rows need the export key (test_t1_keyed.py N-02)
    assert "fetch and verify AIDev first" in capsys.readouterr().err
    assert not (data / "split").exists()
    monkeypatch.setattr(t1_funnel, "load", lambda _: eligible(30))  # stands in for that match
    assert ts.main(args) == 0
    summary = json.loads((data / "split" / "split.json").read_text())
    assert summary["head"] == git(repo, "rev-parse", "HEAD").strip()
    assert summary["clean_tree"] is True
    assert summary["salt_source"] == "explicit --salt, tag prereg-v1 absent in this clone"
    write(repo, {"untracked.txt": "x\n"})
    assert ts.head_state(repo)["clean_tree"] is False
