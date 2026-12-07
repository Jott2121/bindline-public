"""Tests for tools/data/derived_export.py (Jeff's D3; plan §4.3, §4.4; ADR-0013; W1-38).

IDs E-01..E-07, synthetic data only. The fixture is a ledger with three candidates and `derived/`
tables in `gh_pull.py derive`'s shapes; raw pages, `sealed/`, `split/` and a secrets file hold
planted logins with mode 000, so reading any of them fails the run or shows in the output. E-05
runs the real `derive` on test_gh_pull.py's fake GitHub. No owner, repo name or login reaches any
exported byte (E-01, E-05), and `check` refuses an export with an owner/name in it (E-04). E-07
is the dev post-window export (A-33).
"""

import hmac
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from test_gh_pull import KEY, LOGINS, derived
from test_t1_split import SALT, eligible, sealed_table
from tools.data import derived_export as de
from tools.data import gh_pull as gp
from tools.data import t1_split as ts
from tools.data import t1_stats as t1s

PRE = ["2024-09", "2024-10", "2024-11", "2024-12", "2025-01", "2025-02"]
PLANTED = b"alice@example.com renovate[bot] 0123456789abcdef"
XKEY = b"export-only-test-key-0123456789ab"  # BINDLINE_EXPORT_KEY; KEY is the pull key
IDS = {k: de.repo_hid(XKEY, k) for k in ("acme/widgets", "acme/gadgets", "alice/tool", "o/r1")}
WIDGETS = IDS["acme/widgets"].encode()
NAMES = [b"acme", b"widgets", b"gadgets", b"alice", b"tool", b"renovate"]  # owners, names, logins


def _panel_row(month: str, ttm: float = 0.1000000000000001) -> dict[str, Any]:
    counts = dict.fromkeys(gp.COUNT_COLUMNS, 3)
    return {"repo_key": "acme/widgets", "month": month, **counts, "median_ttm_h": ttm}


def _table(path: Path, rows: list[dict[str, Any]], schema: pa.Schema) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("BINDLINE_PULL_KEY", KEY.decode())
    monkeypatch.setenv("BINDLINE_EXPORT_KEY", XKEY.decode())
    data = tmp_path / "data"
    (data / "github").mkdir(parents=True)
    with closing(sqlite3.connect(data / "github" / "pull.sqlite")) as db, db:
        db.executescript(gp.LEDGER_SCHEMA)
        db.executemany(
            "INSERT INTO jobs(repo_key, owner, name, adoption, phase, window_start, window_end,"
            " status, last_error, updated_utc) VALUES (?, '', '', ?, ?, '', '', ?, ?, '')",
            [
                ("acme/widgets", "2025-03", "prs", "done", None),
                ("acme/gadgets", "2025-04", "licence", "done", None),
                ("alice/tool", "2025-02", "licence", "failed", "alice@example.com"),
            ],
        )
        db.executemany(
            "INSERT INTO licences VALUES (?, 0, 0, ?, ?, '2026-10-19T20:00:00Z')",
            [("acme/widgets", "MIT", 1), ("acme/gadgets", "NOASSERTION", 0)],
        )
    _table(data / "derived/panel_v1.parquet", [_panel_row(m) for m in PRE], gp.PANEL_SCHEMA)
    eligibility = [{"repo_key": "acme/widgets", "opened_agent_post": 7}]
    _table(data / "derived/eligibility_v1.parquet", eligibility, gp.ELIGIBILITY_SCHEMA)
    _table(data / "sealed/post_window.parquet", [_panel_row("2025-03", 4242.25)], gp.PANEL_SCHEMA)
    for rel in ("github/raw/p1/acme/widgets/p00001-000.json.gz", "split/split.csv", "secrets.env"):
        (data / rel).parent.mkdir(parents=True, exist_ok=True)
        (data / rel).write_bytes(PLANTED)
        (data / rel).chmod(0)
    return data


def _write(root: Path, out: Path) -> int:
    return de.main(["--data-root", str(root), "write", "--out", str(out)])


def test_e01_writes_only_aggregates_and_public_metadata(root: Path, tmp_path: Path) -> None:
    out = tmp_path / "export"
    assert _write(root, out) == 0
    assert sorted(p.name for p in out.iterdir()) == sorted([*de.OUTPUTS, de.MANIFEST])
    panel = (out / "panel_pre.csv").read_text().splitlines()
    assert [line.split(",")[1] for line in panel[1:]] == PRE
    assert panel[1].endswith(",0.1000,")  # no 16-digit run for the leak check to hit
    assert (out / "eligibility.csv").read_bytes() == b"repo_hid,opened_agent_post\n%b,7\n" % WIDGETS
    repos = (out / "repos.csv").read_text()
    assert f"{IDS['acme/gadgets']},2025-04,licence,done,NOASSERTION,0,0,0\n" in repos
    assert f"{IDS['alice/tool']},2025-02,licence,failed,,,,\n" in repos
    assert "2026-10-19T" not in repos  # no per-repo fetch time (Fable B1)
    everything = b"".join(p.read_bytes() for p in out.iterdir())
    assert not [p for p in [*PLANTED.split(), *NAMES, b"4242.25", KEY, XKEY] if p in everything]
    assert de.main(["check", str(out)]) == 0
    assert _write(root, tmp_path / "again") == 0
    for name in (*de.OUTPUTS, de.MANIFEST):  # the same inputs give the same bytes
        assert (out / name).read_bytes() == (tmp_path / "again" / name).read_bytes()


@pytest.mark.parametrize("change", ["2025-03", "2025-05", "author column", "missing", "todo"])
def test_e02_post_window_and_odd_inputs_refuse(root: Path, tmp_path: Path, change: str) -> None:
    elig = root / "derived/eligibility_v1.parquet"
    if change == "todo":  # the pull is not finished (Fable m3)
        with closing(sqlite3.connect(root / "github/pull.sqlite")) as db, db:
            db.execute("UPDATE jobs SET status = 'todo' WHERE repo_key = 'alice/tool'")
    elif change == "author column":
        pq.write_table(pq.read_table(elig).append_column("author", pa.array(["x"])), elig)
    elif change == "missing":
        elig.unlink()
    else:
        rows = [_panel_row(m) for m in [*PRE, change]]
        _table(root / "derived/panel_v1.parquet", rows, gp.PANEL_SCHEMA)
    assert _write(root, tmp_path / "export") == 2
    assert sorted(p.name for p in tmp_path.iterdir()) == ["data"]


def test_e03_refuses_git_trees_the_checkout_the_data_root_and_an_existing_dir(
    root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "taken").mkdir()
    (tmp_path / "clone" / ".git").mkdir(parents=True)
    for out, reason in [
        (de.REPO / "export-here", f"inside the git working tree {de.REPO}"),
        (tmp_path / "clone" / "export", "inside the git working tree"),
        (root / "export", "must not contain each other"),
        (tmp_path / "taken", "must not exist yet"),
    ]:
        assert _write(root, out) == 2
        assert reason in capsys.readouterr().err
    (tmp_path / ".git").mkdir()
    assert _write(root, tmp_path.parent / f"{tmp_path.name}-export") == 2
    assert f"data root {root} is inside the git working tree" in capsys.readouterr().err


@pytest.mark.parametrize(
    "case",
    [
        ("repos.csv", b",MIT,", b",0123456789abcdef,", "login-like content"),
        ("repos.csv", b"repo_hid,", b"author_login,", "header"),
        ("panel_pre.csv", b",2024-09", b",2024-09 renovate[bot]", "do not fit"),
        ("eligibility.csv", b",7", b"", "do not fit"),
        ("eligibility.csv", b",7", b",8", "does not match"),
        ("summary.json", b'"rows": {', b'"rows": {"login": 1, ', "login-like field"),
        (de.MANIFEST, b"  repos.csv", b" repos.csv", "does not match"),
        ("summary.json", b" }\n}", b' }, "rows": 7\n}', "iterable"),  # exit 2, no traceback
        *[(name, WIDGETS, b"acme/widgets", "do not fit") for name in de.COLUMNS],  # owner/name
    ],
)
def test_e04_the_self_check_fails_closed_on_a_tampered_copy(
    root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], case: tuple[Any, ...]
) -> None:
    name, old, new, error = case
    out, copy = tmp_path / "export", tmp_path / "copy"
    assert _write(root, out) == 0
    shutil.copytree(out, copy)
    (copy / name).write_bytes((copy / name).read_bytes().replace(old, new, 1))
    assert de.main(["check", str(copy)]) == 2
    assert error in capsys.readouterr().err
    (out / "notes.txt").write_text("x\n")
    assert de.main(["check", str(out)]) == 2


def test_e05_exports_what_gh_pull_derive_writes(tmp_path: Path) -> None:
    derived(root := tmp_path / "data")
    de.write(root, tmp_path / "export", XKEY)
    panel = (tmp_path / "export" / "panel_pre.csv").read_text().splitlines()
    assert [line.split(",")[:2] for line in panel[1:]] == [[IDS["o/r1"], m] for m in PRE]
    assert IDS["o/r1"] == hmac.new(XKEY, b"repo:o/r1", "sha256").hexdigest()  # A-0001 Change 3
    everything = b"".join(p.read_bytes() for p in (tmp_path / "export").iterdir())
    assert not [login for login in [*LOGINS, "ghost", "o/r1"] if login.encode() in everything]


def test_e06_needs_its_own_export_key_and_shows_no_key_byte(
    root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for bad in (b"", XKEY[:31], KEY):  # missing, short, the pull key (A-0001 Change 3)
        monkeypatch.setenv("BINDLINE_EXPORT_KEY", bad.decode())
        assert _write(root, tmp_path / "export") == 2
    assert sorted(p.name for p in tmp_path.iterdir()) == ["data"]
    monkeypatch.setenv("BINDLINE_EXPORT_KEY", XKEY.decode())
    assert _write(root, tmp_path / "export") == 0
    printed = "".join(capsys.readouterr()).encode()
    assert printed.count(b"BINDLINE_EXPORT_KEY") == 3
    output = printed + b"".join(p.read_bytes() for p in (tmp_path / "export").iterdir())
    assert not [k for k in (XKEY[:31], KEY) if k in output]  # XKEY[:31] also catches XKEY


def test_e07_the_dev_export_carries_exactly_the_released_dev_rows_by_repo_hid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BINDLINE_PULL_KEY", KEY.decode())
    monkeypatch.setenv("BINDLINE_EXPORT_KEY", XKEY.decode())
    data, rows = tmp_path / "data", eligible(30)
    (data / "github").mkdir(parents=True)
    with closing(sqlite3.connect(data / "github" / "pull.sqlite")) as db, db:
        db.executescript(gp.LEDGER_SCHEMA)
        db.executemany(
            "INSERT INTO jobs(repo_key, owner, name, adoption, phase, window_start, window_end,"
            " status, updated_utc) VALUES (?, '', '', ?, 'prs', '', '', 'done', '')",
            [(r.repo, "2025-03") for r in rows],
        )
    sealed_table(data, [r.repo for r in rows])
    ts.draw(data, rows, SALT, {})
    ts.release_dev(data)
    names = [n for _, n in ts.rank([r.repo for r in rows], SALT)[:9]]
    panel = [{**_panel_row(m), "repo_key": r.repo} for r in rows for m in PRE]
    _table(data / de.INPUTS[1], panel, gp.PANEL_SCHEMA)  # every repository's pre-window rows
    stats = [
        {"repo_key": n, **dict.fromkeys(t1s.COUNTS, 2), "pre_ttm_median_h": 7.5} for n in names
    ]
    _table(data / t1s.RELEASED, stats, t1s.STATS_SCHEMA)
    counts = de.write(data, tmp_path / "dev-export", XKEY, de.DEV)
    assert counts == {"panel_dev_post.csv": 18, "panel_pre_dev.csv": 54, "t1_stats_dev.csv": 9}
    dev = {de.repo_hid(XKEY, n) for n in names}
    for name in counts:  # the pre-window rows of the 21 holdout repositories stay out
        text = (tmp_path / "dev-export" / name).read_text()
        assert {line.split(",")[0] for line in text.splitlines()[1:]} == dev
        assert "/" not in text
    assert de.main(["check", str(tmp_path / "dev-export")]) == 0
    with pytest.raises(de.FailClosedError, match="not exactly the export's files"):
        de.self_check(tmp_path / "dev-export")  # t1_funnel's check takes the pre-window kind only
    holdout = [n for _, n in ts.rank([r.repo for r in rows], SALT)[9:]]
    _table(data / t1s.RELEASED, [*stats, {**stats[0], "repo_key": holdout[0]}], t1s.STATS_SCHEMA)
    with pytest.raises(de.FailClosedError, match="exactly the dev repositories"):
        de.write(data, tmp_path / "x", XKEY, de.DEV)  # a holdout statistics row
    _table(data / t1s.RELEASED, stats, t1s.STATS_SCHEMA)
    late = {**next(p for p in panel if p["repo_key"] == names[0]), "month": "2025-03"}
    _table(data / de.INPUTS[1], [*panel, late], gp.PANEL_SCHEMA)
    with pytest.raises(de.FailClosedError, match="outside a_r-6 to a_r-1"):
        de.write(data, tmp_path / "x", XKEY, de.DEV)  # a post-window month in the pre panel
    _table(data / de.INPUTS[1], panel, gp.PANEL_SCHEMA)
    (data / ts.RELEASED).unlink()
    pq.write_table(pq.read_table(data / ts.SEALED), data / ts.RELEASED)  # holdout rows too
    assert de.main(["--data-root", str(data), "write", "--dev", "--out", str(tmp_path / "x")]) == 2
    assert "exactly the dev repositories" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()
    with closing(sqlite3.connect(data / "github" / "pull.sqlite")) as db, db:
        db.execute("UPDATE jobs SET status = 'running' WHERE rowid = 1")
    with pytest.raises(de.FailClosedError, match="not finished: 1 ledger jobs"):
        de.write(data, tmp_path / "x", XKEY, de.DEV)  # Fable m3
