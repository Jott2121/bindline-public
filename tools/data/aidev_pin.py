"""Pin the AIDev paper-version revision (plan §4.2, W1-15).

- `commits`: list the dataset's commits (id, UTC date, title), to find the paper version.
- `fetch REVISION --include PATTERN...`: download only those files, at that 40-hex revision, into
  `$BINDLINE_DATA/aidev/<REVISION>/`. It refuses unless `HF_HOME` is `$BINDLINE_DATA/hf-cache`, so
  no dataset bytes land in `~/.cache/huggingface`.
- `manifest REVISION --evidence TEXT --table GLOB=NAME...`: hash every pinned file, count parquet
  rows per table, and write `data-manifests/aidev.json`, validated against the v0 schema first.
- `verify`: recompute every file's size, SHA-256 and row count against the manifest, and fail if
  the pinned dataset appears under `~/.cache/huggingface`.

Exit 0 ok, 1 mismatch, 2 fail closed. The data never enters git.
"""

import argparse
import fnmatch
import hashlib
import json
import os
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import huggingface_hub
import jsonschema
import pyarrow.parquet as pq
from huggingface_hub.errors import HfHubHTTPError

REPO = Path(__file__).resolve().parents[2]
DESCRIPTION = "Pin the AIDev paper-version revision: exit 0 ok, 1 mismatch, 2 fail closed."
DATASET = "hao-li/AIDev"
PAPER = "arXiv:2602.09185"
MANIFEST = REPO / "data-manifests" / "aidev.json"
SCHEMA = REPO / "schemas" / "data-manifest.v0.schema.json"
LICENCE_NOTE = (
    "No single dataset licence; each source repository retains its own "
    "(dataset card, via RESEARCH-v2 R-1)"
)
HEX40 = re.compile(r"[0-9a-f]{40}")
TABLE = re.compile(r"[a-z0-9_]+")
CACHE_MARK = "datasets--" + DATASET.replace("/", "--")


class FailClosedError(Exception):
    """An input, the environment or the manifest is unusable: exit 2."""


def _data_root(arg: Path | None) -> Path:
    root = arg or (Path(os.environ["BINDLINE_DATA"]) if os.environ.get("BINDLINE_DATA") else None)
    if root is None:
        raise FailClosedError("set BINDLINE_DATA or pass --data-root")
    return root


def _revision(text: str) -> str:
    if not HEX40.fullmatch(text):
        raise FailClosedError(f"the revision must be a 40-hex commit, not {text!r}")
    return text


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rows(path: Path) -> int:
    return int(pq.ParquetFile(path).metadata.num_rows)


def _validate(manifest: object) -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(manifest, schema)
    except jsonschema.ValidationError as exc:
        raise FailClosedError(f"the manifest breaks the v0 schema: {exc.message}") from None


def commits() -> list[str]:
    found = huggingface_hub.HfApi().list_repo_commits(DATASET, repo_type="dataset")
    return [f"{c.commit_id} {c.created_at.isoformat()} {c.title}" for c in found]


def fetch(root: Path, revision: str, patterns: list[str]) -> str:
    rev = _revision(revision)
    expected = (root / "hf-cache").resolve()
    hf_home = os.environ.get("HF_HOME")
    if not hf_home or Path(hf_home).resolve() != expected:
        raise FailClosedError(
            f"HF_HOME must be {expected}, so nothing lands in ~/.cache/huggingface"
        )
    target = root / "aidev" / rev
    huggingface_hub.snapshot_download(
        repo_id=DATASET,
        repo_type="dataset",
        revision=rev,
        allow_patterns=patterns,
        local_dir=str(target),
    )
    return f"aidev: fetched {DATASET}@{rev} into {target}"


def build_manifest(root: Path, revision: str, evidence: str, tables: list[str]) -> dict[str, Any]:
    rev = _revision(revision)
    pinned = root / "aidev" / rev
    if not pinned.is_dir():
        raise FailClosedError(f"{pinned} does not exist; run fetch first")
    rules: list[tuple[str, str]] = []
    for rule in tables:
        glob, _, table = rule.rpartition("=")
        if not glob or not TABLE.fullmatch(table):
            raise FailClosedError(f"--table takes GLOB=name, not {rule!r}")
        rules.append((glob, table))
    files: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    paths = [p for p in pinned.rglob("*") if p.is_file()]
    for rel in sorted(p.relative_to(pinned).as_posix() for p in paths):
        if rel.startswith(".cache/"):  # snapshot_download's local metadata, not part of the pin
            continue
        entry: dict[str, Any] = {
            "path": rel,
            "bytes": (pinned / rel).stat().st_size,
            "sha256": _sha256(pinned / rel),
        }
        name = next((n for g, n in rules if fnmatch.fnmatchcase(rel, g)), None)
        if name is not None:
            entry["table"], entry["rows"] = name, _rows(pinned / rel)
            counts[name] = counts.get(name, 0) + entry["rows"]
        files.append(entry)
    unmatched = sorted({n for _, n in rules} - set(counts))
    if unmatched:
        raise FailClosedError(f"no file matched the table rule(s) for {', '.join(unmatched)}")
    manifest = {
        "dataset": DATASET,
        "repo_type": "dataset",
        "revision": rev,
        "revision_evidence": evidence,
        "paper": PAPER,
        "retrieved_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": f"huggingface_hub {huggingface_hub.__version__}",
        "files": files,
        "row_counts": counts,
        "columns_used": {},
        "licence_note": LICENCE_NOTE,
    }
    _validate(manifest)
    return manifest


def verify(root: Path, manifest_path: Path) -> tuple[list[str], str]:
    """The problems found, and the summary on success."""
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FailClosedError(f"cannot read {manifest_path} ({type(exc).__name__})") from None
    _validate(manifest)
    pinned = root / "aidev" / manifest["revision"]
    problems: list[str] = []
    counts: dict[str, int] = {}
    for entry in manifest["files"]:
        path = pinned / entry["path"]
        if not path.is_file():
            problems.append(f"{entry['path']}: missing under {pinned}")
            continue
        if path.stat().st_size != entry["bytes"] or _sha256(path) != entry["sha256"]:
            problems.append(f"{entry['path']}: size or SHA-256 differs from the pin")
        if "table" in entry:
            rows = _rows(path)
            if rows != entry["rows"]:
                problems.append(f"{entry['path']}: {rows} rows, the pin says {entry['rows']}")
            counts[entry["table"]] = counts.get(entry["table"], 0) + rows
    if counts != manifest["row_counts"]:
        problems.append(f"row counts {counts} differ from the manifest's {manifest['row_counts']}")
    cache = Path.home() / ".cache" / "huggingface"
    stray = [p for p in cache.rglob("*") if CACHE_MARK in p.name] if cache.is_dir() else []
    if stray:
        problems.append(
            f"~/.cache/huggingface holds {DATASET} ({stray[0]}); keep it in the pin only"
        )
    tables = " · ".join(f"{t} {n}" for t, n in sorted(counts.items()))
    summary = f"aidev: {DATASET}@{manifest['revision']} verified, {len(manifest['files'])} files"
    return problems, f"{summary}; rows: {tables}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aidev_pin.py", description=DESCRIPTION)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("commits")
    for name in ("fetch", "manifest", "verify"):
        sub = commands.add_parser(name)
        sub.add_argument("--data-root", type=Path, help="default: $BINDLINE_DATA")
        if name != "verify":
            sub.add_argument("revision", help="40-hex commit of the dataset repository")
        if name == "fetch":
            sub.add_argument("--include", action="append", required=True, help="allow pattern")
        if name == "manifest":
            sub.add_argument("--evidence", required=True, help="commit title, date, counts")
            sub.add_argument("--table", action="append", required=True, help="GLOB=name")
            sub.add_argument("--out", type=Path, default=MANIFEST)
        if name == "verify":
            sub.add_argument("--manifest", type=Path, default=MANIFEST)
    ns = parser.parse_args(argv)
    try:
        if ns.command == "commits":
            print("\n".join(commits()))
            return 0
        root = _data_root(ns.data_root)
        if ns.command == "fetch":
            print(fetch(root, ns.revision, ns.include))
            return 0
        if ns.command == "manifest":
            text = json.dumps(build_manifest(root, ns.revision, ns.evidence, ns.table), indent=2)
            ns.out.parent.mkdir(parents=True, exist_ok=True)
            ns.out.write_text(text + "\n", encoding="utf-8")
            print(f"aidev: wrote {ns.out}")
            return 0
        problems, summary = verify(root, ns.manifest)
    except (FailClosedError, OSError, ValueError, HfHubHTTPError) as exc:
        print(f"aidev: fail closed: {exc}", file=sys.stderr)
        return 2
    for problem in problems:
        print(f"aidev: FAIL {problem}", file=sys.stderr)
    if problems:
        return 1
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
