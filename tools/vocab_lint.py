"""House-vocabulary lint (plan §1.11, ADR-0012) and the `Z` style rule (plan §3.4).

Fails on every entry of `vocab/house_banned.yaml` (ROADMAP §2 rule 7), matched case-insensitively
as a whole word on raw text (word boundaries, plurals included, no camelCase splitting, so an entry
glued to other letters is not a hit), in the path and text of every tracked file but the list.
In CI (`GITHUB_EVENT_PATH` from a pull_request event) it also checks the PR title and description.
Datetimes in tracked files under `examples/` and `registry/` must end in `Z`. Hits name the entry
number, never the word. Exit 0 clean, 1 hits, 2 fail closed. Standard library only.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DESCRIPTION = "House-vocabulary lint and Z style rule: exit 0 clean, 1 hits, 2 fail closed."
LIST = "vocab/house_banned.yaml"
STYLE_DIRS = ("examples/", "registry/")
WORD = re.compile(r"[A-Za-z]+(?:[ -][A-Za-z]+)*")
ITEM = re.compile(r"  - word: (.+)")
USE = re.compile(r"    use: (.+)")
DATETIME = re.compile(
    r"(?<![\w-])\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?(?![\w:.+-])"
)


class FailClosedError(Exception):
    """The list, the repository or the event file is unusable: exit 2."""


@dataclass(frozen=True)
class Entry:
    word: str
    use: str | None
    pattern: re.Pattern[str]


def load_list(path: Path) -> list[Entry]:
    """The entries of vocab/house_banned.yaml: `words:`, then `- word:` items, optional `use:`."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise FailClosedError(f"cannot read {LIST} ({type(exc).__name__})") from None
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "words:":
        raise FailClosedError(f"{LIST} must start with 'words:'")
    raw: list[dict[str, str]] = []
    for line in lines[1:]:
        if item := ITEM.fullmatch(line):
            raw.append({"word": item[1].strip()})
        elif (use := USE.fullmatch(line)) and raw and "use" not in raw[-1]:
            raw[-1]["use"] = use[1].strip()
        else:
            raise FailClosedError(f"{LIST}: unexpected line {line.strip()!r}")
    entries: list[Entry] = []
    for number, fields in enumerate(raw, 1):
        word = fields["word"]
        if not WORD.fullmatch(word) or word.casefold() in {e.word.casefold() for e in entries}:
            raise FailClosedError(f"{LIST}: entry #{number} is not a new plain word or phrase")
        body = r"[\s-]+".join(map(re.escape, word.split()))
        pattern = re.compile(rf"\b{body}(?:e?s)?\b", re.IGNORECASE)
        entries.append(Entry(word, fields.get("use"), pattern))
    if not entries:
        raise FailClosedError(f"{LIST} lists no entries")
    return entries


def _position(text: str, offset: int, first_line: int) -> tuple[int, int]:
    return text.count("\n", 0, offset) + first_line, offset - text.rfind("\n", 0, offset)


def _hits(label: str, text: str, entries: list[Entry], first_line: int = 1) -> list[str]:
    found: list[tuple[int, int, str]] = []
    for number, entry in enumerate(entries, 1):
        hint = f'write "{entry.use}" instead' if entry.use else "reword"
        for match in entry.pattern.finditer(text):
            line, col = _position(text, match.start(), first_line)
            found.append((line, col, f"{label}:{line}:{col}: house-banned word #{number}; {hint}"))
    return [message for *_, message in sorted(found)]


def _style(label: str, text: str) -> list[str]:
    problems: list[str] = []
    for match in DATETIME.finditer(text):
        if match[1] != "Z":
            line, col = _position(text, match.start(), 1)
            problems.append(f"{label}:{line}:{col}: datetime must end in Z (plan §3.4)")
    return problems


def _tracked(root: Path) -> list[str]:
    exe = shutil.which("git")
    if exe is None:
        raise FailClosedError("git not found")
    argv = [exe, "-C", str(root), "ls-files", "-z"]
    done = subprocess.run(argv, capture_output=True, check=False)  # noqa: S603
    if done.returncode != 0:
        raise FailClosedError(f"git ls-files failed with exit {done.returncode}")
    return [p for p in done.stdout.decode("utf-8", errors="surrogateescape").split("\0") if p]


def _pr_texts() -> list[tuple[str, str]]:
    """The PR title and description when run in CI on a pull_request event, else nothing."""
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path:
        return []
    try:
        event = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FailClosedError(f"cannot read the event file ({type(exc).__name__})") from None
    pr = event.get("pull_request") if isinstance(event, dict) else None
    if not isinstance(pr, dict):
        return []
    return [("<PR title>", str(pr.get("title") or "")), ("<PR body>", str(pr.get("body") or ""))]


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise FailClosedError(f"cannot read {path} ({type(exc).__name__})") from None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vocab_lint.py", description=DESCRIPTION)
    parser.add_argument("files", nargs="*", type=Path, help="check these instead of tracked files")
    parser.add_argument("--root", type=Path, default=REPO, help="repository root")
    ns = parser.parse_args(argv)
    problems: list[str] = []
    try:
        entries = load_list(ns.root / LIST)
        pr = _pr_texts()
        if ns.files:
            for path in ns.files:
                problems += _hits(str(path), _read(path), entries)
            count = len(ns.files)
        else:
            tracked = [rel for rel in _tracked(ns.root) if rel != LIST]
            for rel in tracked:
                problems += _hits(rel, rel, entries, first_line=0)
                if (ns.root / rel).is_file():  # a tracked file deleted in the work tree is skipped
                    text = _read(ns.root / rel)
                    problems += _hits(rel, text, entries)
                    problems += _style(rel, text) if rel.startswith(STYLE_DIRS) else []
            count = len(tracked)
        for label, text in pr:
            problems += _hits(label, text, entries)
    except FailClosedError as exc:
        print(f"vocab: fail closed: {exc}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    print(f"vocab: clean ({count} files{'; PR title and body' if pr else ''})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
