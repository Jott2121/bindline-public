# ADR-0007: Stack and licence

- Status: Accepted
- Date: 2026-10-18 (UTC)
- Deciders: Jeff (approver, via PR-01 merge Y) · Proposer: Engineer
- Item/step: M1 · W1-03

## Context

The repository needs a reproducible Python toolchain, strict static checks, property-based tests
and a licence before any feature work lands.

## Decision

- Python 3.12 (`.python-version`, `requires-python = ">=3.12,<3.13"`).
- uv with a committed `uv.lock`; CI runs `uv lock --check` then `uv sync --locked`.
- pydantic v2 as the only runtime dependency.
- ruff (lint and format), mypy in strict mode with the pydantic plugin.
- pytest with pytest-cov and Hypothesis; profiles `ci` and `dev` in `tests/conftest.py`.
- pre-commit with every remote `rev:` pinned to a 40-hex commit SHA; ruff and mypy run as local
  hooks through `uv run --locked` so hook versions come from the lock.
- Apache-2.0 licence (Q4 DECIDED 2026-10-18).

## Deviation

There is no pinned Hypothesis example database in CI. The `ci` profile uses `derandomize=True`
and `print_blob=True` instead, which supersede it: runs are repeatable and any failure prints a
reproduction blob.

## Consequences and open points

- `[tool.uv] required-version = ">=0.13.1"` is set; uv 0.13.1 accepts it.
- UNVERIFIED: whether `uv sync --locked` verifies each downloaded artifact against the hashes
  recorded in `uv.lock`. `uv.lock` records sha256 hashes, but the uv documentation checked on
  2026-10-18 does not state that sync verifies them.

## Hours

Estimate 60 · actual pending.
