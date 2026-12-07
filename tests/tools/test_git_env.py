"""The test run never inherits a repository from a git hook, IDs GE-01..GE-02 (2026-11-11).

Pushing from a linked worktree ran the pre-push loop with GIT_DIR set to the shared repository;
tests that build throwaway repositories then committed and tagged into it and set core.bare.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from conftest import REPOSITORY_ENV

GIT = shutil.which("git") or "git"
CONFIG = {"GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT"}


def run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # type: ignore[call-overload,no-any-return]  # noqa: S603, PLW1510 - fixed binaries, test-built arguments
        args, capture_output=True, text=True, **kwargs
    )


def test_ge01_the_scrub_list_covers_gits_own_less_the_config_variables() -> None:
    local = run([GIT, "rev-parse", "--local-env-vars"], check=True).stdout.split()
    assert set(local) - CONFIG <= set(REPOSITORY_ENV)  # a variable a newer git adds fails here
    assert not [name for name in REPOSITORY_ENV if name in os.environ]


def test_ge02_a_hook_launched_run_leaves_the_outer_repository_alone(tmp_path: Path) -> None:
    outer, inner = tmp_path / "outer", tmp_path / "inner"
    run([GIT, "init", "-q", str(outer)], check=True)
    before = (outer / ".git" / "config").read_text(encoding="utf-8")
    probe = tmp_path / "test_probe.py"
    probe.write_text(
        "import subprocess\n"
        "def test_probe():\n"
        f"    subprocess.run([{GIT!r}, 'init', '-q', '--bare', {str(inner)!r}], check=True)\n"
        f"    subprocess.run([{GIT!r}, '-C', {str(inner)!r}, 'config', 'x.y', 'z'], check=True)\n",
        encoding="utf-8",
    )
    conftest = (Path(__file__).parents[1] / "conftest.py").read_text(encoding="utf-8")
    (tmp_path / "conftest.py").write_text(conftest, encoding="utf-8")
    env = {**os.environ, "GIT_DIR": str(outer / ".git"), "GIT_WORK_TREE": str(outer)}
    pytest = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-cov"]
    done = run([*pytest, "--rootdir", str(tmp_path), str(probe)], env=env, cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (outer / ".git" / "config").read_text(encoding="utf-8") == before
    assert (inner / "config").is_file()
