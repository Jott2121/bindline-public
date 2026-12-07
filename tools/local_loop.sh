#!/usr/bin/env bash
# The local loop (CLAUDE.md), run by the pre-push hook: a failing step blocks the push.
# Install once per clone: uv run --locked pre-commit install
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export HYPOTHESIS_PROFILE=ci  # what ci.yml runs, whatever the caller's shell exports
uv sync --locked --quiet
uv run --locked pre-commit run --all-files --hook-stage pre-commit
uv run --locked pytest -q -p no:cacheprovider
