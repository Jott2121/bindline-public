"""receipts-check v0 (plan §1.11): every number in a public file is traced or allowlisted.

Scope comes from `receipts/receipts.toml` (`public_paths`). A line is traced when it carries at
least one `[r:<id>]` or `[s:<id>]` tag and every tag on it resolves: `[r:<id>]` to
`receipts/<id>.json` (`command`, `commit`, `output_sha256`, `created_utc`), `[s:<id>]` to a
`docs/sources.yaml` entry with `status: VERIFIED`. On any other line every digit must belong to an
allowlisted token: a year 1900-2099, a valid ISO date or datetime, a version with a leading `v` (or
a quoted or comparator-led version inside a ```toml fence), a § reference, an ID such as T1,
ADR-0001 or Apache-2.0, or a list ordinal at the start of the line. Exit 0 clean, 1 untraced
numbers or unresolved tags, 2 fail closed (unusable config, sources file or input). Standard
library only.
"""

import argparse
import json
import re
import sys
import tomllib
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DESCRIPTION = (
    "receipts-check v0: exit 0 clean, 1 untraced numbers or unresolved tags, 2 fail closed."
)
CONFIG = Path("receipts") / "receipts.toml"
SOURCES = Path("docs") / "sources.yaml"
RECEIPT_KEYS = {"command", "commit", "output_sha256", "created_utc"}

TAG = re.compile(r"\[([rs]):([^\]\s]*)\]")
TAG_ID = re.compile(r"[a-z0-9][a-z0-9-]*")
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
FENCE = re.compile(r"\s*(?:```|~~~)\s*([\w+-]*)\s*")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
ISO = re.compile(
    r"(?<![\w.])\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?(?!\w)"
)
ALLOW = (
    re.compile(r"(?<![\w.])(?:19|20)\d{2}(?!\w|[.,]\d)"),  # years 1900-2099
    re.compile(r"(?<![\w.])v\d+(?:\.\d+)*(?!\w)"),  # versions with a leading v
    re.compile(r"§+\s?\d+(?:\.\d+)*[a-z]?(?:\s?[\u2013-]\s?\d+(?:\.\d+)*[a-z]?)?"),  # § refs
    re.compile(r"(?<![\w.])[A-Z][A-Za-z]*-?\d+[a-z]?(?:[.-]\d+[a-z]?)*\u2032?(?!\w)"),  # IDs
)
ORDINAL = re.compile(r"\s*(?:[-*+]\s+)?\d+[.)](?=\s|$)")  # matched on the raw line only
TOML_VERSION = re.compile(r"(?<=[<>=~!\"'])\d+(?:\.\d+)*")
SOURCE_ITEM = re.compile(r"  - (\w+): ?(.*)")
SOURCE_FIELD = re.compile(r"    (\w+): ?(.*)")


class FailClosedError(Exception):
    """The config, the sources file or an input is unusable: exit 2."""


def _blank(match: re.Match[str]) -> str:
    return " " * len(match[0])


def _is_date(text: str) -> bool:
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return False
    return True


def _matches(pattern: re.Pattern[str], value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _is_utc(value: object) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def _receipt_problem(path: Path) -> str:
    """Empty if `path` is a well-formed receipt, else the first reason it is not."""
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return f"unreadable JSON ({type(exc).__name__})"
    if not isinstance(body, dict) or set(body) != RECEIPT_KEYS:
        return "keys must be exactly " + ", ".join(sorted(RECEIPT_KEYS))
    checks = [
        (isinstance(body["command"], str) and body["command"].strip() != "", "empty command"),
        (_matches(HEX40, body["commit"]), "commit not 40-hex"),
        (_matches(HEX64, body["output_sha256"]), "output_sha256 not 64-hex"),
        (_is_utc(body["created_utc"]), "created_utc not an ISO time ending in Z"),
    ]
    return next((message for ok, message in checks if not ok), "")


def load_sources(path: Path) -> dict[str, str]:
    """`id -> status` from docs/sources.yaml: `sources: []`, or `sources:` and `- id:` items."""
    lines = [
        ln for ln in _read(path).splitlines() if ln.strip() and not ln.lstrip().startswith("#")
    ]
    if lines == ["sources: []"]:
        return {}
    if not lines or lines[0] != "sources:":
        raise FailClosedError(f"{SOURCES} must be 'sources: []' or start with 'sources:'")
    items: list[dict[str, str]] = []
    for line in lines[1:]:
        item, field = SOURCE_ITEM.fullmatch(line), SOURCE_FIELD.fullmatch(line)
        if item:
            items.append({})
        match = item or field
        if match is None or not items or match[1] in items[-1]:
            raise FailClosedError(f"{SOURCES}: unexpected line {line.strip()!r}")
        items[-1][match[1]] = match[2].strip().strip('"')
    statuses: dict[str, str] = {}
    for entry in items:
        if "id" not in entry or "status" not in entry or entry["id"] in statuses:
            raise FailClosedError(f"{SOURCES}: every entry needs a unique id and a status")
        statuses[entry["id"]] = entry["status"]
    return statuses


def load_config(root: Path) -> list[str]:
    """The public paths from receipts/receipts.toml, each a file inside `root`."""
    try:
        data = tomllib.loads(_read(root / CONFIG))
    except ValueError as exc:
        raise FailClosedError(f"{CONFIG} is not valid TOML ({exc})") from None
    paths = data.get("public_paths")
    if set(data) != {"public_paths"} or not isinstance(paths, list):
        raise FailClosedError(f"{CONFIG} must hold only public_paths, a list of paths")
    base = root.resolve()
    for p in paths:
        full = (root / str(p)).resolve()
        if not isinstance(p, str) or Path(p).is_absolute() or not full.is_relative_to(base):
            raise FailClosedError(f"{CONFIG}: {p!r} is not a path inside the repository")
        if not full.is_file():
            raise FailClosedError(f"{CONFIG}: {p} does not exist")
    return list(paths)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise FailClosedError(f"cannot read {path} ({type(exc).__name__})") from None


class Checker:
    """Checks public text against the receipts under `root` and the verified sources."""

    def __init__(self, root: Path, sources: dict[str, str]) -> None:
        self.root = root
        self.sources = sources
        self.tagged = 0

    def check(self, label: str, text: str) -> list[str]:
        problems: list[str] = []
        fence: str | None = None
        for n, line in enumerate(text.splitlines(), 1):
            if marker := FENCE.fullmatch(line):
                fence = marker[1].lower() if fence is None else None
                continue
            problems += self._line(f"{label}:{n}", line, toml=fence == "toml")
        return problems

    def _line(self, where: str, line: str, *, toml: bool) -> list[str]:
        tags = list(TAG.finditer(line))
        bad = [
            f"{where}:{t.start() + 1}: {t[0]} {why}" for t in tags if (why := self._unresolved(t))
        ]
        if tags and not bad:
            self.tagged += 1
            return []
        rest = TAG.sub(_blank, ORDINAL.sub(_blank, line, count=1) if ORDINAL.match(line) else line)
        rest = ISO.sub(lambda m: _blank(m) if _is_date(m[0]) else m[0], rest)
        for pattern in (*ALLOW, TOML_VERSION) if toml else ALLOW:
            rest = pattern.sub(_blank, rest)
        return bad + [
            f'{where}:{m.start() + 1}: untraced number "{m[0]}"' for m in NUMBER.finditer(rest)
        ]

    def _unresolved(self, tag: re.Match[str]) -> str:
        """Empty if the tag resolves, else why not."""
        kind, rid = tag[1], tag[2]
        if not TAG_ID.fullmatch(rid):
            return "has a bad id (lowercase letters, digits and hyphens)"
        if kind == "s":
            status = self.sources.get(rid)
            if status is None:
                return f"is not an entry in {SOURCES}"
            return "" if status == "VERIFIED" else f"cites a source that is {status}, not VERIFIED"
        path = self.root / "receipts" / f"{rid}.json"
        if not path.is_file():
            return f"does not resolve: receipts/{rid}.json is missing"
        why = _receipt_problem(path)
        return f"cites a malformed receipt ({why})" if why else ""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="receipts_check.py", description=DESCRIPTION)
    parser.add_argument("files", nargs="*", type=Path, help="check these instead of public_paths")
    parser.add_argument(
        "--root", type=Path, default=REPO, help="repository root (default: this one)"
    )
    ns = parser.parse_args(argv)
    try:
        checker = Checker(ns.root, load_sources(ns.root / SOURCES))
        targets = [str(f) for f in ns.files] if ns.files else load_config(ns.root)
        base = Path() if ns.files else ns.root
        problems = [p for label in targets for p in checker.check(label, _read(base / label))]
    except FailClosedError as exc:
        print(f"receipts: fail closed: {exc}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    print(f"receipts: clean ({len(targets)} files, {checker.tagged} tagged lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
