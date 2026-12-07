"""Aggregates-only export of the field panel from Jeff's Mac (D3; plan §4.3, §4.4; ADR-0013).

`write --out DIR` reads `github/pull.sqlite` (read-only) and the two `derived/` tables, never raw
pages, `sealed/`, `split/` or the token, and writes the CSVs in COLUMNS keyed by `repo_hid` (no
owner or name; A-0001 Change 3), summary.json and MANIFEST.sha256; `check DIR` repeats its
self-check on a copy. `write --dev` is the dev export (DEV): after `t1_split.py
release-dev` and `t1_stats.py derive`, the released dev rows (months a_r to a_r+2), the dev
repositories' pre-window panel rows and their released T1 statistics, under the same rules, checked
against `split/` and the ledger; it never reads `sealed/`. Key, held-back data, Mac steps:
docs/data/derived-export.md. Exit 0/2.
"""

import argparse
import csv
import hashlib
import hmac
import json
import re
import shutil
import sqlite3
import sys
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

if not __package__:  # run as `python tools/data/derived_export.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.data import gh_pull, t1_stats

REPO = Path(__file__).resolve().parents[2]
INPUTS = ("github/pull.sqlite", "derived/panel_v1.parquet", "derived/eligibility_v1.parquet")

INT, FLAG = r"\d{1,9}", r"[01]?"
ID = r"[0-9a-f]{64}"  # repo_hid: no owner or name
MONTH = r"\d{4}-\d{2}"
FLOAT = r"(-?\d{1,9}\.\d{4})?"  # hours to 4 places: no run of 16 digits
COLUMNS: dict[str, dict[str, str]] = {  # every column of every CSV, with the pattern of its cells
    "repos.csv": {
        "repo_hid": ID,
        "adoption": MONTH,
        "phase": r"licence|prs",
        "status": r"todo|running|done|gone|failed",
        "spdx": r"([A-Za-z0-9.+-]{1,64})?",
        **dict.fromkeys(("is_fork", "is_archived", "allowed"), FLAG),
    },  # no fetch time: jobs run in owner/name order, so it would undo the key (Fable B1)
    "panel_pre.csv": {
        "repo_hid": ID,
        "month": MONTH,
        **dict.fromkeys(gh_pull.COUNT_COLUMNS, INT),
        "median_ttm_h": FLOAT,
        "median_ttm_h_nobot": FLOAT,
    },
    "eligibility.csv": {"repo_hid": ID, "opened_agent_post": INT},
}
SUMMARY_KEYS = ("exporter_sha256", "inputs_sha256", "rows")
OUTPUTS = (*COLUMNS, "summary.json")
MANIFEST = "MANIFEST.sha256"
BAD_INPUT = (OSError, ValueError, TypeError, KeyError)  # e.g. a summary.json of the wrong shape
# Bytes no allowed cell holds: API actor fields, bot suffixes, e-mail, 16-hex HMAC pseudonyms.
LEAK = re.compile(rb'(?i)"login"|__typename|mergedby|\[bot\]|@|(?<![\da-f])[\da-f]{16}(?![\da-f])')
FIELD = re.compile(r"(?i)login|author|user|actor|email|merge[dr]_?by|hmac|body|title|diff")


@dataclass(frozen=True)
class Kind:
    """One export's CSVs (with their columns' cell patterns) and the inputs it hashes."""

    columns: dict[str, dict[str, str]]
    inputs: tuple[str, ...]

    @property
    def outputs(self) -> tuple[str, ...]:
        return (*self.columns, "summary.json")


PRE = Kind(COLUMNS, INPUTS)
RELEASED = "derived/post_window_dev_v1.parquet"  # t1_split.RELEASED
STATS_COLUMNS = {  # t1_stats.STATS_SCHEMA, keyed by repo_hid (docs/t1/adapter-design.md T1-1)
    "repo_hid": ID,
    **dict.fromkeys(t1_stats.COUNTS, INT),
    **dict.fromkeys(t1_stats.MEDIANS, FLOAT),
}
DEV = Kind(
    {
        "panel_dev_post.csv": COLUMNS["panel_pre.csv"],
        "panel_pre_dev.csv": COLUMNS["panel_pre.csv"],
        "t1_stats_dev.csv": STATS_COLUMNS,
    },
    (
        "github/pull.sqlite",
        "split/split.json",
        "split/assignment.csv",
        RELEASED,
        INPUTS[1],
        t1_stats.RELEASED,
    ),
)


class FailClosedError(Exception):
    """An input or the export is unusable or unsafe: exit 2."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest(directory: Path, outputs: Sequence[str] = OUTPUTS) -> str:
    return "".join(f"{_sha256(directory / name)}  {name}\n" for name in outputs)


def _git_tree(path: Path) -> Path | None:
    """The nearest directory at or above `path` that holds `.git`, if any."""
    return next((p for p in (path, *path.parents) if (p / ".git").exists()), None)


def _guard(root: Path, out: Path) -> None:
    if not root.is_dir():
        raise FailClosedError(f"data root {root} is not a directory")
    if (tree := _git_tree(root)) is not None:
        raise FailClosedError(f"data root {root} is inside the git working tree {tree}")
    tree = REPO if out.is_relative_to(REPO) else _git_tree(out.parent)
    if tree is not None:
        raise FailClosedError(f"output {out} is inside the git working tree {tree}")
    if out.is_relative_to(root) or root.is_relative_to(out):
        raise FailClosedError(f"output {out} and data root {root} must not contain each other")
    if out.exists() or not out.parent.is_dir():
        raise FailClosedError(f"output {out} must not exist yet, and its parent must")


def _cell(value: Any) -> str:
    return "" if value is None else f"{value:.4f}" if isinstance(value, float) else str(value)


def repo_hid(key: bytes, repo_key: str) -> str:
    """HMAC-SHA-256 of UTF-8 `repo:<owner/name>` (lower-cased) under BINDLINE_EXPORT_KEY's bytes."""
    return hmac.new(key, f"repo:{repo_key.lower()}".encode(), hashlib.sha256).hexdigest()


def export_key() -> bytes:
    """`$BINDLINE_EXPORT_KEY`: 32 bytes or more, never the pull key (A-0001 Change 3)."""
    key = gh_pull._secret("BINDLINE_EXPORT_KEY").encode()
    if len(key) < gh_pull.MIN_KEY_BYTES or key == gh_pull._secret("BINDLINE_PULL_KEY").encode():
        raise FailClosedError("BINDLINE_EXPORT_KEY is under 32 bytes or is the pull key")
    return key


def _adoption(root: Path) -> dict[str, str]:
    """a_r of every repository whose PR phase is done, from the ledger opened read-only."""
    uri = (root / INPUTS[0]).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute(
            "SELECT repo_key, adoption FROM jobs WHERE phase = 'prs' AND status = 'done'"
        ).fetchall()
    return dict(rows)


def _dev_rows(root: Path, key: bytes) -> dict[str, list[list[str]]]:
    """The released dev rows, keyed by repo_hid: exactly the dev side, months a_r to a_r+2."""
    split = json.loads((root / DEV.inputs[1]).read_text(encoding="utf-8"))
    if _sha256(root / DEV.inputs[2]) != split["assignment_sha256"]:
        raise FailClosedError("split/assignment.csv does not match split/split.json")
    with (root / DEV.inputs[2]).open(newline="", encoding="utf-8") as handle:
        dev = {row["repo"] for row in csv.DictReader(handle) if row["side"] == "dev"}
    table = pq.read_table(root / RELEASED)
    if table.schema.names != gh_pull.PANEL_SCHEMA.names:
        raise FailClosedError(f"{RELEASED} does not have the panel's columns")
    rows, adoption = table.to_pylist(), _adoption(root)
    if {r["repo_key"] for r in rows} != dev:
        raise FailClosedError(f"{RELEASED} does not hold exactly the dev repositories")
    for r in rows:  # errors name no repository: a KeyError would print its owner/name
        a_r = gh_pull.month_index(adoption.get(r["repo_key"], "0000-00"))
        if not a_r <= gh_pull.month_index(r["month"]) <= a_r + gh_pull.POST_MONTHS:
            raise FailClosedError(f"{RELEASED} holds a month outside a_r to a_r+2")
    pre = [r for r in pq.read_table(root / INPUTS[1]).to_pylist() if r["repo_key"] in dev]
    if {r["repo_key"] for r in pre} != dev:
        raise FailClosedError(f"{INPUTS[1]} does not hold every dev repository")
    for r in pre:
        a_r = gh_pull.month_index(adoption.get(r["repo_key"], "0000-00"))
        if not a_r - gh_pull.PRE_MONTHS <= gh_pull.month_index(r["month"]) < a_r:
            raise FailClosedError(f"{INPUTS[1]} holds a month outside a_r-6 to a_r-1")
    stats = pq.read_table(root / t1_stats.RELEASED)
    if stats.schema.names != t1_stats.STATS_SCHEMA.names:
        raise FailClosedError(f"{t1_stats.RELEASED} does not have the statistics' columns")
    if sorted(r["repo_key"] for r in stats.to_pylist()) != sorted(dev):
        raise FailClosedError(f"{t1_stats.RELEASED} does not hold exactly the dev repositories")
    out = {}
    for name, table in (("panel_dev_post.csv", rows), ("panel_pre_dev.csv", pre),
                        ("t1_stats_dev.csv", stats.to_pylist())):  # fmt: skip
        columns = [*DEV.columns[name]][1:]
        cells = [[repo_hid(key, r["repo_key"]), *(_cell(r[c]) for c in columns)] for r in table]
        out[name] = sorted(cells)
    return out


def _rows(root: Path, key: bytes) -> dict[str, list[list[str]]]:
    """Every output row, checked against the ledger's a_r, keyed by repo_hid, sorted."""
    uri = (root / INPUTS[0]).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        jobs = db.execute(
            "SELECT j.repo_key, j.adoption, j.phase, j.status, l.spdx, l.is_fork, l.is_archived,"
            " l.allowed FROM jobs j LEFT JOIN licences l USING (repo_key)"
        ).fetchall()
    adoption = {k: a for k, a, phase, state, *_ in jobs if (phase, state) == ("prs", "done")}
    tables = {}
    for name, rel, schema in (
        ("panel_pre.csv", INPUTS[1], gh_pull.PANEL_SCHEMA),
        ("eligibility.csv", INPUTS[2], gh_pull.ELIGIBILITY_SCHEMA),
    ):
        table = pq.read_table(root / rel)
        if table.schema.names != schema.names:
            raise FailClosedError(f"{rel} has columns {table.schema.names}, not {schema.names}")
        tables[name] = table.to_pylist()
    for row in tables["panel_pre.csv"]:
        a_r = adoption.get(row["repo_key"])
        if a_r is None or gh_pull.month_index(row["month"]) >= gh_pull.month_index(a_r):
            raise FailClosedError(
                f"{INPUTS[1]} holds {repo_hid(key, row['repo_key'])} {row['month']}, which is not"
                f" before a_r ({a_r}): post-window rows stay sealed, so the export refuses"
            )
    if missing := {r["repo_key"] for r in tables["eligibility.csv"]} - adoption.keys():
        raise FailClosedError(f"{INPUTS[2]} names {len(missing)} repositories without a done job")
    out = {"repos.csv": [list(map(_cell, j)) for j in jobs]}
    for name, rows in tables.items():
        out[name] = [[r["repo_key"], *(_cell(r[c]) for c in [*COLUMNS[name]][1:])] for r in rows]
    return {n: sorted([repo_hid(key, r[0]), *r[1:]] for r in rows) for n, rows in out.items()}


def self_check(directory: Path, kind: Kind = PRE) -> None:
    """Fail closed unless DIR holds exactly the outputs, every cell fits its column and no byte
    pattern or field name could carry a login; then check the manifest."""
    found = sorted(p.name for p in directory.iterdir())
    if found != sorted((*kind.outputs, MANIFEST)):
        raise FailClosedError(f"{directory} holds {found}, not exactly the export's files")
    for name, columns in kind.columns.items():
        with (directory / name).open(newline="", encoding="utf-8") as handle:
            header, *rows = list(csv.reader(handle))
        if header != list(columns):
            raise FailClosedError(f"{name}: header {header} is not {list(columns)}")
        for n, row in enumerate(rows, 2):
            bad = [c for c, v in zip(columns, row, strict=False) if not re.fullmatch(columns[c], v)]
            if len(row) != len(columns) or bad:
                raise FailClosedError(f"{name}:{n}: cells in {bad or 'the row'} do not fit")
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    if tuple(summary) != SUMMARY_KEYS or set(summary["inputs_sha256"]) != set(kind.inputs):
        raise FailClosedError("summary.json does not have the export's keys")
    names = [*(c for cols in kind.columns.values() for c in cols), *summary["rows"]]
    if hits := [n for n in names if FIELD.search(n)]:
        raise FailClosedError(f"login-like field names: {hits}")
    for name in (*kind.outputs, MANIFEST):
        if hit := LEAK.search((directory / name).read_bytes()):
            raise FailClosedError(f"{name}: login-like content at byte {hit.start()}")
    if (directory / MANIFEST).read_text(encoding="utf-8") != _manifest(directory, kind.outputs):
        raise FailClosedError(f"{MANIFEST} does not match the files it lists")


def write(root: Path, out: Path, key: bytes, kind: Kind = PRE) -> dict[str, int]:
    """Write the export to a staging directory, self-check it, then rename it to `out`."""
    root, out = root.resolve(), out.resolve()
    _guard(root, out)
    if missing := [rel for rel in kind.inputs if not (root / rel).is_file()]:
        raise FailClosedError(f"missing under the data root: {missing}")
    with closing(sqlite3.connect((root / INPUTS[0]).as_uri() + "?mode=ro", uri=True)) as db:
        sql = "SELECT count(*) FROM jobs WHERE status IN ('todo', 'running')"
        if busy := db.execute(sql).fetchone()[0]:
            raise FailClosedError(f"the pull is not finished: {busy} ledger jobs todo or running")
    rows = (_dev_rows if kind is DEV else _rows)(root, key)
    counts = {name: len(r) for name, r in sorted(rows.items())}
    stage = out.with_name(f".{out.name}.partial")
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir()
    try:
        for name, columns in kind.columns.items():
            with (stage / name).open("w", newline="", encoding="utf-8") as handle:
                csv.writer(handle, lineterminator="\n").writerows([list(columns), *rows[name]])
        summary = {"exporter_sha256": _sha256(Path(__file__)), "rows": counts}
        summary["inputs_sha256"] = {rel: _sha256(root / rel) for rel in kind.inputs}
        text = json.dumps(summary, indent=1, sort_keys=True) + "\n"  # keys in SUMMARY_KEYS order
        (stage / "summary.json").write_text(text, encoding="utf-8")
        (stage / MANIFEST).write_text(_manifest(stage, kind.outputs), encoding="utf-8")
        self_check(stage, kind)
        stage.rename(out)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="derived_export.py", description=__doc__)
    parser.add_argument("--data-root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    first = sub.add_parser("write", help="write a new export directory")
    first.add_argument("--out", type=Path, required=True)
    first.add_argument("--dev", action="store_true", help="the dev post-window rows (release-dev)")
    sub.add_parser("check", help="self-check an export directory").add_argument("dir", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            self_check(args.dir, DEV if (args.dir / "panel_dev_post.csv").exists() else PRE)
            print(f"check: {args.dir} passes the self-check and its manifest")
            return 0
        root = gh_pull.data_root(args.data_root)  # the pull's root rule
        counts = write(root, args.out, export_key(), DEV if args.dev else PRE)
        print("write: " + ", ".join(f"{n} {k} rows" for k, n in counts.items()) + f" in {args.out}")
    except (FailClosedError, gh_pull.FailClosedError, sqlite3.Error, *BAD_INPUT) as exc:
        print(f"derived_export: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
