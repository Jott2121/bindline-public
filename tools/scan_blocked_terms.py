"""Employer blocked-terms scan (plan §1.9). Standard library only.

CI runs the trusted ``main`` copy as ``python3 -I -S tools/scan_blocked_terms.py``. No term is
stored: ``blocked_terms.hmac`` holds sorted ``<hex64> <kind>`` lines, each the HMAC-SHA-256 of a
normalised rendering under ``BLOCKED_TERMS_KEY``. Hits print a location and an entry or pattern
number, never the matched text. Exit 0 = clean, 1 = hit, 2 = fail closed.
"""

import argparse
import bisect
import getpass
import hmac
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path, PurePosixPath

KEY_ENV = "BLOCKED_TERMS_KEY"
PATTERNS_ENV = "BLOCKED_PATTERNS_EXTRA"
DEFAULT_DIGESTS = Path(__file__).resolve().parent / "blocked_terms.hmac"
REPO_ROOT = DEFAULT_DIGESTS.parent.parent
DEFAULT_CANARY = REPO_ROOT / "tests" / "fixtures" / "scan" / "canary.expected.json"
KINDS = ("term", "canary")
MAX_TOKENS = 5
MAX_BYTES = 5 * 1024 * 1024
BINARY_SNIFF = 8192
MAX_LINE = 10_000  # regex stage window: bounds backtracking
OVERLAP = 200  # windows overlap so a match on a window edge is still seen
KEY_BYTES = 32
_DIGEST_LINE = re.compile(r"([0-9a-f]{64}) (term|canary)")
_SHA = re.compile(r"[0-9a-f]{40}")
_PRINTABLE = re.compile(rb"[\x20-\x7e\t]{4,}")


class FailClosedError(Exception):
    """Exit 2. Messages never carry a term, a key or a pattern."""


@dataclass(frozen=True, order=True)
class Hit:
    label: str
    line: int  # 0 = the file path itself
    col: int
    kind: str  # term | canary | pattern
    number: int  # digest-file line or pattern index, 1-based

    def __str__(self) -> str:
        what = "pattern" if self.kind == "pattern" else "entry"
        return f"{self.label}:{self.line}:{self.col}: BLOCKED ({what} #{self.number})"


@cache
def _fold(ch: str) -> str:
    """NFKC, strip combining marks (NFKD), casefold; anything outside [a-z0-9] becomes a space."""
    text = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", ch))
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return "".join(c if c.isascii() and c.isalnum() else " " for c in text)


def _boundary(prev: str, ch: str, nxt: str) -> bool:
    """camelCase, ACRONYMWord and letter-digit boundaries, read on the source text."""
    if prev.islower() and ch.isupper():
        return True
    if prev.isupper() and ch.isupper() and nxt.islower():
        return True
    return (prev.isalpha() and ch.isdigit()) or (prev.isdigit() and ch.isalpha())


def tokenize(text: str) -> list[tuple[str, int]]:
    """Normalised tokens, each with the index of its first source character."""
    tokens: list[tuple[str, int]] = []
    buf: list[str] = []
    start, prev = 0, ""
    for i, ch in enumerate(text):
        if unicodedata.combining(ch):
            continue  # stripped: a mark neither splits nor joins tokens
        if buf and _boundary(prev, ch, text[i + 1 : i + 2]):
            tokens.append(("".join(buf), start))
            buf = []
        for c in _fold(ch):
            if c == " ":
                if buf:
                    tokens.append(("".join(buf), start))
                    buf = []
            else:
                if not buf:
                    start = i
                buf.append(c)
        prev = ch
    if buf:
        tokens.append(("".join(buf), start))
    return tokens


def renderings(term: str) -> set[str]:
    """The space-joined and the concatenated rendering that enrolment stores."""
    words = [t for t, _ in tokenize(term)]
    if not 1 <= len(words) <= MAX_TOKENS:
        raise FailClosedError(f"normalises to {len(words)} tokens; 1 to {MAX_TOKENS} allowed")
    return {" ".join(words), "".join(words)}


def digest(key: bytes, text: str) -> str:
    return hmac.digest(key, text.encode("ascii"), "sha256").hex()


class Scanner:
    def __init__(
        self, key: bytes, table: dict[str, tuple[int, str]], patterns: Sequence[re.Pattern[str]]
    ) -> None:
        self.key, self.table, self.patterns = key, table, patterns

    def scan_text(self, label: str, text: str) -> list[Hit]:
        starts = [0, *(m.end() for m in re.finditer("\n", text))]
        found: dict[int, tuple[int, str]] = {}  # source offset -> lowest matching entry
        tokens = tokenize(text)
        for i, (_, offset) in enumerate(tokens):
            words = [t for t, _ in tokens[i : i + MAX_TOKENS]]
            for n in range(1, len(words) + 1):
                for form in {" ".join(words[:n]), "".join(words[:n])}:
                    entry = self.table.get(digest(self.key, form))
                    if entry and (offset not in found or entry < found[offset]):
                        found[offset] = entry
        hits: set[Hit] = set()
        for offset, (number, kind) in found.items():
            line = bisect.bisect_right(starts, offset)
            hits.add(Hit(label, line, offset - starts[line - 1] + 1, kind, number))
        for lineno, line_text in enumerate(text.split("\n"), 1):
            for begin in range(0, max(len(line_text), 1), MAX_LINE - OVERLAP):
                chunk = line_text[begin : begin + MAX_LINE]
                for number, pattern in enumerate(self.patterns, 1):
                    for m in pattern.finditer(chunk):
                        if m.end() > m.start():
                            hits.add(Hit(label, lineno, begin + m.start() + 1, "pattern", number))
                if begin + MAX_LINE >= len(line_text):
                    break
        return sorted(hits)


def load_key() -> bytes | None:
    """The 32-byte key, or None when it is unset. A malformed key always fails closed."""
    raw = os.environ.get(KEY_ENV, "").strip()
    if not raw:
        return None
    try:
        key = bytes.fromhex(raw)
    except ValueError:
        key = b""
    if len(key) != KEY_BYTES:
        raise FailClosedError(f"{KEY_ENV} must be {2 * KEY_BYTES} hex characters")
    return key


def load_digests(path: Path) -> dict[str, tuple[int, str]]:
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise FailClosedError(f"cannot read the digest file ({type(exc).__name__})") from None
    if not lines:
        raise FailClosedError("the digest file is empty")
    if lines != sorted(set(lines)):
        raise FailClosedError("the digest file is not sorted and de-duplicated")
    table: dict[str, tuple[int, str]] = {}
    for number, line in enumerate(lines, 1):
        m = _DIGEST_LINE.fullmatch(line)
        if not m or m[1] in table:
            raise FailClosedError(f"digest line {number} is malformed or repeats a digest")
        table[m[1]] = (number, m[2])
    return table


def load_patterns() -> list[re.Pattern[str]]:
    sources = [s for s in os.environ.get(PATTERNS_ENV, "").splitlines() if s.strip()]
    patterns = []
    for number, source in enumerate(sources, 1):
        try:
            pattern = re.compile(source, re.IGNORECASE)
        except re.error:
            raise FailClosedError(f"pattern #{number} invalid") from None
        if pattern.search("") is not None:
            raise FailClosedError(f"pattern #{number} matches the empty string")
        patterns.append(pattern)
    return patterns


def _git(repo: Path, *args: str) -> str:
    exe = shutil.which("git")
    if exe is None:
        raise FailClosedError("git not found")
    done = subprocess.run([exe, "-C", str(repo), *args], capture_output=True, check=False)  # noqa: S603
    if done.returncode != 0:
        raise FailClosedError(f"git {args[0]} failed with exit {done.returncode}")
    return done.stdout.decode("utf-8", errors="surrogateescape")


def _decode(data: bytes) -> str:
    """UTF-8 text, or for a binary (NUL in the first 8 KB) its printable runs, one per line."""
    if b"\0" in data[:BINARY_SNIFF]:
        return "\n".join(m.group().decode("ascii") for m in _PRINTABLE.finditer(data))
    return data.decode("utf-8", errors="replace")


def scan_repo(scanner: Scanner, repo: Path) -> tuple[list[Hit], int]:
    """Contents and paths of every tracked file. Symlinks are scanned as their target string."""
    paths = [p for p in _git(repo, "ls-files", "-z").split("\0") if p]
    hits: list[Hit] = []
    for number, rel in enumerate(paths, 1):
        shown = rel.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
        path_hits = scanner.scan_text(shown, shown)
        label = f"<path #{number}>" if path_hits else shown
        hits += [replace(h, label=label, line=0) for h in path_hits]
        full = repo / rel
        try:
            info = full.lstat()
            if stat.S_ISLNK(info.st_mode):
                text = str(full.readlink())
            elif not stat.S_ISREG(info.st_mode):
                continue  # a submodule: its path was scanned above
            elif info.st_size >= MAX_BYTES:
                raise FailClosedError(f"{label} is 5 MB or larger and was not scanned")
            else:
                text = _decode(full.read_bytes())
        except OSError:
            raise FailClosedError(f"cannot read tracked file {label}") from None
        hits += scanner.scan_text(label, text)
    return hits, len(paths)


def _get(obj: object, *keys: str) -> object:
    for k in keys:
        if not isinstance(obj, dict) or k not in obj:
            raise FailClosedError("the event file lacks " + ".".join(keys))
        obj = obj[k]
    return obj


def _text(obj: object, *keys: str, sha: bool = False) -> str:
    value = _get(obj, *keys)
    if value is None and keys[-1] == "body":
        return ""
    if not isinstance(value, str) or (sha and not _SHA.fullmatch(value)):
        raise FailClosedError("the event file has a bad " + ".".join(keys))
    return value


def _messages(repo: Path, rev: str) -> list[tuple[str, str]]:
    out = _git(repo, "log", "--format=%H%x00%B%x1e", rev, "--")
    records = (r.lstrip("\n").partition("\0") for r in out.split("\x1e"))
    return [(f"<commit {sha[:7]}>", msg) for sha, _, msg in records if sha]


def event_texts(repo: Path) -> list[tuple[str, str]]:
    """PR title, body, head branch and commits on pull_request; pushed commit messages on push."""
    name, path = os.environ.get("GITHUB_EVENT_NAME"), os.environ.get("GITHUB_EVENT_PATH")
    if not name or not path:
        raise FailClosedError("--ci needs GITHUB_EVENT_NAME and GITHUB_EVENT_PATH")
    try:
        event: object = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise FailClosedError("cannot read the event file") from None
    if name == "pull_request":
        texts = [
            ("<pr-title>", _text(event, "pull_request", "title")),
            ("<pr-body>", _text(event, "pull_request", "body")),
            ("<head-ref>", _text(event, "pull_request", "head", "ref")),
        ]
        base = _text(event, "pull_request", "base", "sha", sha=True)
        head = _text(event, "pull_request", "head", "sha", sha=True)
        return texts + _messages(repo, f"{base}..{head}")
    if name == "push":
        commits = _get(event, "commits") or [_get(event, "head_commit")]
        if not isinstance(commits, list):
            raise FailClosedError("the event file has a bad commits")
        return [
            (f"<commit {_text(c, 'id', sha=True)[:7]}>", _text(c, "message"))
            for c in commits
            if c is not None
        ]
    return []


def history_texts(repo: Path) -> list[tuple[str, str]]:
    """Every commit message reachable from HEAD and every annotated tag message."""
    texts = _messages(repo, "HEAD")
    fmt = "--format=%(objecttype)%00%(objectname)%00%(contents)%1e"
    for record in _git(repo, "for-each-ref", fmt, "refs/tags").split("\x1e"):
        kind, _, rest = record.lstrip("\n").partition("\0")
        sha, _, message = rest.partition("\0")
        if kind == "tag":
            texts.append((f"<tag {sha[:7]}>", message))
    return texts


@dataclass(frozen=True)
class Canary:
    path: str  # repo-relative, as recorded in canary.expected.json
    line: int
    count: int


def load_canary(expected_file: Path) -> tuple[Canary, str]:
    """The expectation in ``expected_file`` and the text of the fixture beside it."""
    try:
        raw = json.loads(expected_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise FailClosedError("cannot read the canary expectation file") from None
    valid = isinstance(raw, dict) and set(raw) == {"path", "line", "kind", "count"}
    valid = valid and raw["kind"] == "canary" and isinstance(raw["path"], str)
    if not valid or not all(type(raw[k]) is int and raw[k] > 0 for k in ("line", "count")):
        raise FailClosedError("the canary expectation file is malformed")
    canary = Canary(raw["path"], raw["line"], raw["count"])
    try:
        text = _decode((expected_file.parent / PurePosixPath(canary.path).name).read_bytes())
    except OSError:
        raise FailClosedError("cannot read the canary fixture") from None
    return canary, text


def check_canary(scanner: Scanner, expected_file: Path) -> Canary:
    """Step 1: the trusted fixture beside ``expected_file`` gives exactly the expected hits."""
    canary, text = load_canary(expected_file)
    hits = [h for h in scanner.scan_text(canary.path, text) if h.kind != "pattern"]
    if len(hits) != canary.count or any((h.kind, h.line) != ("canary", canary.line) for h in hits):
        raise FailClosedError("canary mismatch: the fixture does not give exactly the expected hit")
    return canary


def _notice(message: str, *, ci: bool) -> str:
    return f"::notice title=scan::{message}" if ci else f"scan: {message}"


def _scan(ns: argparse.Namespace) -> int:
    key = load_key()
    if key is None and ns.require_key:
        raise FailClosedError(f"{KEY_ENV} is not set")
    if key is None:
        print(f"scan: WARNING: {KEY_ENV} not set; skipped (CI uses --require-key)", file=sys.stderr)
        return 0
    table, patterns = load_digests(ns.digests), load_patterns()
    if not patterns:
        print(_notice(f"{PATTERNS_ENV} is empty; pattern stage skipped", ci=ns.ci))
    scanner = Scanner(key, table, patterns)
    canary = check_canary(scanner, ns.canary) if ns.canary else None
    hits, files = scan_repo(scanner, ns.repo)
    texts = event_texts(ns.repo) if ns.ci else []
    if ns.all_history_messages:
        texts += history_texts(ns.repo)
    for label, text in texts:
        hits += scanner.scan_text(label, text)
    if canary:
        # Step 2: only the canary itself, at its expected place, is allowed in the scanned tree.
        where = (canary.path, canary.line, "canary")
        allowed = [h for h in hits if (h.label, h.line, h.kind) == where][: canary.count]
        hits = [h for h in hits if h not in allowed]
        print(f"scan: canary {canary.count}/{canary.count} on the expected line")
    for hit in sorted(hits):
        print(hit)
    if hits:
        print(f"scan: {len(hits)} hit(s)")
        return 1
    print(f"scan: clean ({files} files, {len(texts)} messages, {len(table)} digests)")
    return 0


def _need_key() -> bytes:
    key = load_key()
    if key is None:
        raise FailClosedError(f"{KEY_ENV} is not set")
    return key


def _enrol(key: bytes, ns: argparse.Namespace, known: dict[str, str]) -> None:
    """Add the fixture's canary, then prompted entries, to ``known``; write the file if any is new.

    Only counts are printed: never a term, the canary or a digest.
    """
    canary, text = load_canary(ns.canary)
    lines = text.splitlines()
    word = lines[canary.line - 1] if len(lines) >= canary.line else ""
    word = word.strip().lower().replace("-", "")
    if not re.fullmatch("[a-z0-9]+", word):
        raise FailClosedError("the canary line is not one word of letters and digits")
    new: list[str] = []
    mark = digest(key, word)
    if known.get(mark, "canary") != "canary":
        raise FailClosedError("the canary digest is enrolled as a term")
    if mark not in known:
        known[mark] = "canary"
        new.append(mark)
    while (entry := getpass.getpass(f"{ns.kind} to enrol (empty line ends): ")).strip():
        words = len(tokenize(entry))
        if not 1 <= words <= MAX_TOKENS:
            why = f"has {words} words; max is {MAX_TOKENS}" if words else "has no letters or digits"
            print(f"enroll: that entry {why} - try again")
            continue
        added = sorted({d for d in (digest(key, f) for f in renderings(entry)) if d not in known})
        known.update(dict.fromkeys(added, ns.kind))
        new += added
        print(f"enroll: {'enrolled' if added else 'already enrolled, skipped'}")
    if new:
        tmp = ns.digests.with_name(ns.digests.name + ".tmp")
        tmp.write_text("".join(f"{d} {k}\n" for d, k in sorted(known.items())), encoding="ascii")
        tmp.replace(ns.digests)
    kinds = list(known.values())
    print(
        f"enroll: {len(new)} new digest(s); the file has {kinds.count('canary')} canary and"
        f" {kinds.count('term')} term digest(s)"
    )


def _enroll(ns: argparse.Namespace) -> int:
    key = _need_key()
    path: Path = ns.digests
    known = {d: kind for d, (_, kind) in load_digests(path).items()} if path.exists() else {}
    _enrol(key, ns, known)
    return 0


def _setup(ns: argparse.Namespace) -> int:
    """A fresh digest file under the current key, then the check CI runs."""
    key = _need_key()
    if ns.digests.exists() and not ns.replace:
        raise FailClosedError("the digest file exists (old key); rerun with --replace")
    _enrol(key, ns, {})
    check = argparse.Namespace(digests=ns.digests, repo=ns.repo, canary=ns.canary)
    check.require_key, check.ci, check.all_history_messages = True, False, False
    try:
        code = _scan(check)
    except FailClosedError as exc:
        print(f"scan: FAIL CLOSED: {exc}", file=sys.stderr)
        code = 2
    print("setup: check PASSED" if code == 0 else f"setup: check FAILED (exit {code})")
    return code


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args[:1] in (["enroll"], ["setup"]) else ""
    parser = argparse.ArgumentParser(
        prog="scan_blocked_terms.py",
        description="Employer blocked-terms scan: exit 0 clean, 1 hit, 2 fail closed.",
    )
    parser.add_argument("--digests", type=Path, default=DEFAULT_DIGESTS)
    if command:
        parser.add_argument(
            "--canary", type=Path, default=DEFAULT_CANARY, help="its line is enrolled"
        )
        parser.set_defaults(kind="term")
    if command == "enroll":
        parser.add_argument("--kind", choices=KINDS, default="term")
    elif command == "setup":
        parser.add_argument("--repo", type=Path, default=REPO_ROOT)
        parser.add_argument("--replace", action="store_true", help="discard the old digest file")
    else:
        parser.add_argument("--repo", type=Path, default=Path())
        parser.add_argument("--canary", type=Path, help="canary.expected.json (trusted copy)")
        parser.add_argument("--require-key", action="store_true", help="fail closed without key")
        parser.add_argument("--ci", action="store_true", help="also scan GITHUB_EVENT_PATH text")
        parser.add_argument("--all-history-messages", action="store_true")
    ns = parser.parse_args(args[1:] if command else args)
    try:
        return {"enroll": _enroll, "setup": _setup, "": _scan}[command](ns)
    except FailClosedError as exc:
        print(f"scan: FAIL CLOSED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
