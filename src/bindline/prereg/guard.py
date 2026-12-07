"""Runner guard (plan §2.5): a scored run refuses a protocol that is not frozen.

`require_frozen(test_id)` is the first call in every scored-run entry point. For protocol P
(`prereg/<test_id>-*.md`) it finds the newest `prereg-*` tag whose manifest lists P (the rule is
manifest membership, not tag name) and exits 3 with `REFUSED: protocol <P> not frozen` unless all
of these hold (COMMON §2):
- that tag verifies against `.github/allowed_signers`;
- every file in that manifest, not only P, hashes at HEAD to its manifest line;
- the whole working tree is clean (`git status --porcelain` prints nothing);
- `uv lock --check` passes (a missing `uv` is a refusal, not a skip);
- every amendment whose `Tests affected:` line names the test, or that has no such line, is listed
  in the newest tag's manifest.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

from bindline.prereg.manifest import (
    SIGNERS,
    PreregError,
    git,
    manifest_at,
    prereg_tags,
    sha256_lf,
    show,
    tag_verifies,
)

REFUSED_EXIT = 3
TEST_ID = re.compile(r"T[1-9]")
TESTS_LINE = re.compile(r"^\s*(?:[-*]\s*)?Tests affected:\s*(.+)$", re.MULTILINE)


def _touches(text: str, test_id: str) -> bool:
    match = TESTS_LINE.search(text)
    return match is None or test_id in re.findall(r"T[1-9]", match[1])


def _locate(root: Path, test_id: str) -> tuple[str, str, str]:
    """(protocol, tag, reason) for the newest `prereg-*` tag whose manifest lists the protocol."""
    pattern = f"prereg/{test_id}-*.md"
    if not TEST_ID.fullmatch(test_id):
        return pattern, "", "unknown test id"
    found = sorted(p.relative_to(root).as_posix() for p in root.glob(pattern))
    if len(found) != 1:
        return pattern, "", f"{len(found)} protocol files match"
    tags = prereg_tags(root)
    tag = next((t for t in tags if found[0] in (manifest_at(root, t) or {})), "")
    return found[0], tag, "" if tag else "no prereg-* tag lists it"


def _untagged_amendment(root: Path, test_id: str) -> str:
    """Why an amendment touching the test is not yet frozen, or an empty string."""
    tags = prereg_tags(root)
    latest = manifest_at(root, tags[0]) or {} if tags else {}
    for path in sorted((root / "prereg" / "amendments").glob("*.md")):
        rel = path.relative_to(root).as_posix()
        if rel not in latest and _touches(path.read_text(encoding="utf-8"), test_id):
            return f"amendment {rel} is not in the newest prereg-* tag's manifest"
    return ""


def _lock_problem(root: Path) -> str:
    """Why `uv lock --check` does not pass in `root`, or an empty string."""
    uv = shutil.which("uv")
    if uv is None:
        return "uv is not on PATH, so uv lock --check cannot run"
    done = subprocess.run(  # noqa: S603 - fixed uv binary and arguments
        [uv, "lock", "--check"], cwd=root, capture_output=True, check=False
    )
    return "" if done.returncode == 0 else "uv lock --check failed"


def _changed_frozen_file(root: Path, tag: str) -> str:
    """The first file in `tag`'s manifest whose bytes at HEAD differ from its line, or ''."""
    for path, digest in sorted((manifest_at(root, tag) or {}).items()):
        head = show(root, "HEAD", path)
        if head is None or sha256_lf(head) != digest:
            return path
    return ""


def _check(root: Path, test_id: str) -> tuple[str, str, str]:
    """(protocol, tag, reason): an empty reason means the protocol is frozen under `tag`."""
    protocol, tag, reason = _locate(root, test_id)
    if reason:
        return protocol, tag, reason
    if not tag_verifies(root, tag):
        return protocol, tag, f"{tag} does not verify against {SIGNERS}"
    changed = _changed_frozen_file(root, tag)
    if changed:
        return protocol, tag, f"{changed} at HEAD differs from {tag}"
    status = git(root, "status", "--porcelain")
    if status.returncode != 0 or status.stdout.strip():
        return protocol, tag, "the working tree has uncommitted changes"
    problem = _lock_problem(root)
    if problem:
        return protocol, tag, problem
    return protocol, tag, _untagged_amendment(root, test_id)


def require_frozen(test_id: str, root: Path | None = None) -> str:
    """Return the tag that freezes `test_id`'s protocol, or exit 3 (plan §2.5)."""
    try:
        if root is None:
            top = git(Path.cwd(), "rev-parse", "--show-toplevel")
            root = Path(top.stdout.decode().strip()) if top.returncode == 0 else Path.cwd()
        protocol, tag, reason = _check(root, test_id)
    except (PreregError, OSError, ValueError) as exc:
        protocol, tag, reason = f"prereg/{test_id}-*.md", "", str(exc)
    if reason:
        sys.stderr.write(f"REFUSED: protocol {protocol} not frozen ({reason})\n")
        raise SystemExit(REFUSED_EXIT)
    return tag
