"""Tests for tools/data/t1_keyed.py and the draw from repo_hid rows (A-0001 Change 3; A-33).

IDs N-01..N-07. Synthetic AIDev rows, a synthetic pin and throwaway keys only; no test reads
`$BINDLINE_DATA`. N-02 draws end-to-end from `repo_hid` rows as `t1_split.py draw` does on the Mac.
"""

import hashlib
import hmac
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from prereg_repo import commit, make_repo, write
from test_derived_export import XKEY
from test_gh_pull import KEY, full_pull, ledger
from test_t1_split import ADR, SALT, adr_0010
from tools.data import derived_export as de
from tools.data import gh_pull, t1_funnel
from tools.data import t1_keyed as tk
from tools.data import t1_split as ts

REV = "f" * 40
AGENTS = ["Claude_Code", "Devin", "Copilot"]


def names(n: int) -> list[str]:
    return [f"own{i:02d}/repo{i:02d}" for i in range(n)]


@pytest.fixture
def data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A data root with a pinned AIDev table: 32 step-0 candidates, one left-censored repo."""
    monkeypatch.setenv("BINDLINE_PULL_KEY", KEY.decode())
    monkeypatch.setenv("BINDLINE_EXPORT_KEY", XKEY.decode())
    months = ["2025-03", "2025-04", "2025-04", "2025-05"]  # a_r, then 3 agent PRs post-window
    rows = [
        (n, f"{m}-02T00:00:00Z", AGENTS[i % 3]) for i, n in enumerate(names(32)) for m in months
    ]
    rows += [("left/censored", f"{m}-02T00:00:00Z", "Devin") for m in ("2024-12", *["2025-01"] * 3)]
    table = tmp_path / "data" / "aidev" / REV / "all_pull_request.parquet"
    table.parent.mkdir(parents=True)
    urls = [f"https://api.github.com/repos/{n.upper()}" for n, _, _ in rows]
    columns = {
        "repo_url": urls,
        "created_at": [c for _, c, _ in rows],
        "agent": [a for *_, a in rows],
    }
    pq.write_table(pa.table(columns), table)
    pin = {
        "revision": REV,
        "files": [{"path": table.name, "sha256": hashlib.sha256(table.read_bytes()).hexdigest()}],
    }
    (tmp_path / "aidev.json").write_text(json.dumps(pin), encoding="utf-8")
    monkeypatch.setattr(gh_pull, "AIDEV_MANIFEST", tmp_path / "aidev.json")
    return tmp_path / "data"


def listed(found: list[str], stages: dict[str, str] | None = None) -> list[t1_funnel.Row]:
    stages = stages or {}
    return [
        t1_funnel.Row(de.repo_hid(XKEY, n), stages.get(n, ""), "x" if n in stages else "")
        for n in found
    ]


def test_n01_the_match_is_one_to_one_both_ways_or_nothing() -> None:
    found = names(4)
    assert tk.match(listed(found), found, XKEY) == {de.repo_hid(XKEY, n): n for n in found}
    for rows, message in [
        (listed(found[:3]), "1 step-0 candidates have no row: the draw stops"),
        (listed([*found, "x/y"]), "1 rows match no step-0 candidate"),
        (listed([*found, found[0]]), "share a repo_hid"),
        ([t1_funnel.Row(n, "", "") for n in found], "repo_hid rows only"),
    ]:
        with pytest.raises(tk.FailClosedError, match=message):
            tk.match(rows, found, XKEY)
    with pytest.raises(tk.FailClosedError, match="no step-0 candidate"):
        tk.match(listed(found), found, b"another-export-key-0123456789abcdef")


def test_n02_draw_from_repo_hid_rows_ranks_the_names_and_prints_no_name(
    data: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path)
    found = names(32)
    write(repo, {rel: f"{rel}\n" for rel in ts.HASHED})
    adr_0010(repo, SALT)
    t1_funnel.write(listed(found, {found[0]: "deviation-2"}), repo / "eligible.csv")
    quoted = [
        hashlib.sha256((repo / p).read_bytes()).hexdigest() for p in (*ts.HASHED, "eligible.csv")
    ]
    write(repo, {ADR: "\n".join(quoted) + "\n"})
    commit(repo, "split adr")
    monkeypatch.setattr(ts, "REPO", repo)
    write(data, {gh_pull.DERIVE_MANIFEST: json.dumps({"agent_logins_sha256": quoted[1]})})
    args = ["--data-root", str(data), "draw", "--split-adr", ADR, "--salt", SALT]
    assert ts.main([*args, "--eligible", str(repo / "eligible.csv")]) == 0
    out = capsys.readouterr().out
    assert "draw: n = 31, dev 9, holdout 22" in out
    assert out.splitlines()[-1].startswith(f"{de.repo_hid(XKEY, found[0])}: ")
    assert "/" not in out
    assert "own" not in out
    lines = (data / "split" / "assignment.csv").read_text().splitlines()[1:]
    assert [line.split(",")[0] for line in lines] == [n for _, n in ts.rank(found[1:], SALT)]


def test_n03_a_candidate_without_a_row_or_another_pin_stops_the_draw_and_the_match(
    data: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    t1_funnel.write(listed(names(31)), tmp_path / "eligible.csv")
    assert (
        tk.main(["--data-root", str(data), "match", "--eligible", str(tmp_path / "eligible.csv")])
        == 2
    )
    assert "1 step-0 candidates have no row" in capsys.readouterr().err
    with pytest.raises(tk.FailClosedError, match="no row"):
        ts.named_rows(data, listed(names(31)))
    (data / "aidev" / REV / "all_pull_request.parquet").write_bytes(b"changed")
    with pytest.raises(tk.FailClosedError, match=r"differs from data-manifests/aidev\.json"):
        tk.aidev_table(data)


def test_n04_agent_mix_counts_eligible_repositories_per_agent_and_prints_only_counts(
    data: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    found = names(32)
    t1_funnel.write(listed(found, {found[0]: "step-4", found[1]: "step-5"}), tmp_path / "e.csv")
    assert (
        tk.main(["--data-root", str(data), "agent-mix", "--eligible", str(tmp_path / "e.csv")]) == 0
    )
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "match: 32 rows, one-to-one with 32 step-0 candidates"
    rest = "Copilot 10, Cursor 0, Devin {}, OpenAI_Codex 0"
    assert out[1:4:2] == [
        f"agent mix, step 0's two conditions: 33 repositories; Claude_Code 11, {rest.format(12)}",
        f"agent mix, eligible: 30 repositories; Claude_Code 10, {rest.format(10)}",
    ]


def test_n05_exclusions_are_written_by_repo_hid_and_refuse_a_name_in_the_reason(
    data: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, out = tmp_path / "names.csv", tmp_path / "exclusions.csv"
    run = ["--data-root", str(data), "exclusions", str(source), "--out", str(out)]
    for text in ("repo,reason\nx/y,mirror\n", "repo,reason\nOwn01/Repo01,fork of repo01\n"):
        source.write_text(text, encoding="utf-8")
        assert tk.main(run) == 2
        assert "not a step-0 candidate, or its reason names it" in capsys.readouterr().err
    source.write_text("repo,reason\nOwn01/Repo01,a mirror (reviewed)\n", encoding="utf-8")
    assert tk.main(run) == 0
    hid = de.repo_hid(XKEY, "own01/repo01")
    assert out.read_text() == f"repo_hid,reason\n{hid},a mirror (reviewed)\n"
    assert t1_funnel.read_exclusions(out) == {hid: "a mirror (reviewed)"}
    assert tk.main(run) == 2  # never overwrites


LEDGER_PAGES = "SELECT sha256, fetched_utc FROM pages"


def test_n06_pull_manifest_is_one_sorted_keyed_list_deterministic_and_complete(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BINDLINE_PULL_KEY", KEY.decode())
    monkeypatch.setenv("BINDLINE_EXPORT_KEY", XKEY.decode())
    full_pull(root := tmp_path / "data")
    run = ["--data-root", str(root), "pull-manifest", "--out"]
    assert tk.main([*run, str(tmp_path / "a.json")]) == 0
    assert tk.main([*run, str(tmp_path / "a.json")]) == 2  # never overwrites
    assert tk.main([*run, str(tmp_path / "b.json")]) == 0
    blob = (tmp_path / "a.json").read_bytes()
    assert blob == (tmp_path / "b.json").read_bytes()
    assert f"a.json sha256 {hashlib.sha256(blob).hexdigest()}" in capsys.readouterr().out
    doc = json.loads(blob)
    assert b"/" not in blob  # no owner/name, no page path
    assert doc["query_sha256"]["prs"] == hashlib.sha256(gh_pull.PR_QUERY.encode()).hexdigest()
    assert (doc["repositories"], doc["pages"]) == (1, 4)
    entries = doc["page_hmac_sha256"]
    assert entries == sorted(entries)  # one list: no grouping (A33-F2)
    assert de.repo_hid(XKEY, "o/r1").encode() not in blob
    with ledger(root) as db:
        pages = db.execute(LEDGER_PAGES).fetchall()
    assert not [p for p in pages if p[0].encode() in blob]  # no bare page hash (Fable B-1)
    assert not [t for _, t in pages if t.encode() in blob.split(b"page_hmac")[1]]  # Fable B1
    for k, match in ((XKEY, True), (KEY, False)):  # only the export key checks an entry
        keyed = [hmac.new(k, sha.encode(), "sha256").hexdigest() for sha, _ in pages]
        assert (sorted(keyed) == entries) is match
        assert bool(set(keyed) & set(entries)) is match


def test_n07_pull_manifest_refuses_an_unfinished_pull(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BINDLINE_PULL_KEY", KEY.decode())
    monkeypatch.setenv("BINDLINE_EXPORT_KEY", XKEY.decode())
    full_pull(root := tmp_path / "data")
    with ledger(root) as db:  # commits on exit
        db.execute("UPDATE jobs SET status = 'running' WHERE rowid = 1")
    out = tmp_path / "a.json"
    assert tk.main(["--data-root", str(root), "pull-manifest", "--out", str(out)]) == 2
    assert "not finished: 1 ledger jobs todo or running" in capsys.readouterr().err
    assert not out.exists()
