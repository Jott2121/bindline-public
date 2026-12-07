"""Temporary git repositories for the pre-registration tests (moved verbatim from 015d721).

Tests whose names contain "signed" create SSH-signed tags with throwaway keys and need
`ssh-keygen` (OpenSSH 8.2 or later). `export` copies a repository as ADR-0039's export tool will:
the tree, one fresh commit, no tags, and a PROVENANCE.md holding the tag block.
"""

import os
import shutil
import subprocess
from pathlib import Path

from tools import prereg_freeze as pf

GIT = shutil.which("git") or "git"
SSH_KEYGEN = shutil.which("ssh-keygen") or "ssh-keygen"
BASE = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
BASE += ["-c", "tag.gpgsign=false", "-c", "init.defaultBranch=main"]
SIGN = ["-c", "gpg.format=ssh", "-c", "gpg.ssh.program=ssh-keygen"]
SCOPE = {
    "prereg/COMMON.md": "# COMMON\n",
    **{f"prereg/T{n}-test-{n}.md": f"# T{n}\n" for n in range(1, 8)},
    "docs/adr/0009-version-unknown.md": "# ADR-0009\n",
    "vocab/task_class.yaml": "classes: []\n",
}
AMENDMENT = "prereg/amendments/A-0001-fix.md"


def git(repo: Path, *args: str, when: int | None = None) -> str:
    env = None
    if when is not None:  # distinct tagger dates make "newest tag" deterministic
        env = {**os.environ, "GIT_COMMITTER_DATE": f"{1_800_000_000 + when} +0000"}
    done = subprocess.run(  # noqa: S603 - fixed git binary, test-built arguments
        [GIT, *BASE, "-C", str(repo), *args], check=True, capture_output=True, text=True, env=env
    )
    return done.stdout


def keypair(tmp_path: Path, name: str) -> Path:
    key = tmp_path / name
    subprocess.run(  # noqa: S603 - fixed ssh-keygen binary, test-built arguments
        [SSH_KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", str(key)], check=True
    )
    return key


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")


def make_repo(tmp_path: Path, signer: Path | None = None) -> Path:
    """The scope files, a README and (with `signer`) .github/allowed_signers, committed."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    write(repo, {**SCOPE, "prereg/README.md": "# commands\n"})
    if signer is not None:
        public = " ".join(signer.with_suffix(".pub").read_text().split()[:2])
        write(repo, {".github/allowed_signers": f'prereg-operator namespaces="git" {public}\n'})
    commit(repo, "scope")
    return repo


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def freeze(repo: Path) -> None:
    assert pf.main(["manifest", "--root", str(repo)]) == 0
    commit(repo, "manifest")


def tag(repo: Path, name: str, key: Path | None, when: int = 0) -> None:
    if key is None:
        git(repo, "tag", "-a", name, "-m", name, when=when)
    else:
        git(repo, *SIGN, "-c", f"user.signingkey={key}", "tag", "-s", name, "-m", name, when=when)


def export(source: Path, dest: Path) -> Path:
    """`source`'s working tree in a new one-commit repository at `dest`, with PROVENANCE.md."""
    section = pf.render_tag_section(source)
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns(".git"))
    git(dest, "init", "-q")
    write(dest, {pf.PROVENANCE: f"# Provenance\n\n{section}"})
    commit(dest, "export")
    return dest
