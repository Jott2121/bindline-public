"""The freeze manifest and prereg-* tag helpers shared by tools/prereg_freeze.py and the guard.

The manifest is prereg/MANIFEST.sha256 in sha256sum format over LF-normalized bytes (plan §2.4).
Tag signatures are checked with `git tag -v` against .github/allowed_signers, using ssh-keygen as
the verifier, which needs only public keys.
"""

import hashlib
import re
import shutil
import subprocess
from pathlib import Path

MANIFEST = "prereg/MANIFEST.sha256"
SIGNERS = ".github/allowed_signers"
LINE = re.compile(r"([0-9a-f]{64})  (\S+)")


class PreregError(Exception):
    """The repository state cannot be read; callers fail closed."""


def sha256_lf(data: bytes) -> str:
    """SHA-256 of `data` with CRLF line endings normalized to LF, as the manifest records it."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def parse_manifest(text: str) -> dict[str, str]:
    """`path -> sha256` from MANIFEST.sha256 text (sha256sum format)."""
    entries: dict[str, str] = {}
    for n, line in enumerate(text.splitlines(), 1):
        match = LINE.fullmatch(line)
        if match is None or match[2] in entries:
            raise PreregError(f"{MANIFEST} line {n} is malformed or repeats a path")
        entries[match[2]] = match[1]
    return entries


def git(root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    exe = shutil.which("git")
    if exe is None:
        raise PreregError("git not found")
    return subprocess.run([exe, "-C", str(root), *args], capture_output=True, check=False)  # noqa: S603


def prereg_tags(root: Path) -> list[str]:
    """The `prereg-*` tags, newest tagger date first (ties broken by name, descending)."""
    done = git(root, "for-each-ref", "--format=%(taggerdate:unix) %(refname:short)", "refs/tags")
    if done.returncode != 0:
        raise PreregError(f"git for-each-ref failed with exit {done.returncode}")
    rows: list[tuple[int, str]] = []
    for line in done.stdout.decode("utf-8", errors="replace").splitlines():
        when, _, name = line.partition(" ")
        if name.startswith("prereg-"):
            rows.append((int(when) if when.isdigit() else 0, name))
    return [name for _, name in sorted(rows, reverse=True)]


def show(root: Path, ref: str, path: str) -> bytes | None:
    done = git(root, "show", f"{ref}:{path}")
    return done.stdout if done.returncode == 0 else None


def manifest_at(root: Path, ref: str) -> dict[str, str] | None:
    """The manifest committed at `ref`, or None if there is none."""
    data = show(root, ref, MANIFEST)
    if data is None:
        return None
    try:
        return parse_manifest(data.decode("utf-8"))
    except UnicodeDecodeError:
        raise PreregError(f"{MANIFEST} at {ref} is not UTF-8") from None


def tag_verifies(root: Path, tag: str) -> bool:
    """True if `git tag -v` accepts the tag against allowed_signers, verified by ssh-keygen."""
    signers = root / SIGNERS
    if not signers.is_file():
        return False
    config = ["-c", f"gpg.ssh.allowedSignersFile={signers.resolve()}"]
    config += ["-c", "gpg.ssh.program=ssh-keygen"]  # verification needs only public keys
    return git(root, *config, "tag", "-v", tag).returncode == 0
