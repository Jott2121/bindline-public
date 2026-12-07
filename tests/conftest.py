"""Shared test configuration: Hypothesis profiles selected by HYPOTHESIS_PROFILE.

The default is `ci`, the profile `ci.yml` sets, so the local loop (`CLAUDE.md`), which stands in
for `ci-ok` under D4's local gate, runs the same fixed examples with no per-example deadline. A
failure then reproduces on a rerun, and a slow machine cannot fail a test on timing alone. Set
HYPOTHESIS_PROFILE=dev for Hypothesis's own defaults: random examples, a deadline, a database.

A test marked `history` needs this repository's git history or its prereg-* tags. In a public
export, marked by `PROVENANCE.md` at the repository root (ADR-0039 step 1), it is skipped with the
one reason below; everywhere else it runs. Tests that build their own throwaway repositories need
no mark.

A git hook (the pre-push loop) runs with GIT_DIR and friends set; from a linked worktree they
point at the shared repository, and tests that build throwaway repositories with `git -C` would
then commit, tag and reconfigure that repository instead (2026-11-11). They are removed here,
before any test runs. Config variables (GIT_CONFIG*) are left alone.
"""

import os
from pathlib import Path

import pytest
from hypothesis import settings

REPOSITORY_ENV = (  # `git rev-parse --local-env-vars`, less GIT_CONFIG, _PARAMETERS and _COUNT
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_OBJECT_DIRECTORY", "GIT_DIR", "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_SHALLOW_FILE", "GIT_COMMON_DIR",
    "GIT_INTERNAL_SUPER_PREFIX",  # listed by git up to 2.39 (Apple's git through Xcode 16)
)  # fmt: skip
for _name in REPOSITORY_ENV:
    os.environ.pop(_name, None)

settings.register_profile(
    "ci", derandomize=True, max_examples=200, deadline=None, database=None, print_blob=True
)
settings.register_profile("dev")
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


EXPORT_MARKER = "PROVENANCE.md"  # the same marker tools/prereg_freeze.py verify reads
HISTORY_REASON = "needs the private repository's git history or prereg-* tags; this is an export"


def is_export(root: Path) -> bool:
    """True if `root` is a public export: PROVENANCE.md, the export's marker, is present."""
    return (root / EXPORT_MARKER).exists(follow_symlinks=False)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", f"history: skipped in a public export ({HISTORY_REASON})")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip every test marked `history` when the repository root carries the export's marker."""
    if not is_export(config.rootpath):
        return
    skip = pytest.mark.skip(reason=HISTORY_REASON)
    for item in items:
        if item.get_closest_marker("history") is not None:
            item.add_marker(skip)
