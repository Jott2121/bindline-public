# ADR-0020: The M5 frontier is frozen by hash

- Status: Accepted (merged on Jeff's Y A-46)
- Date (UTC): 2026-11-06 · Deciders: Jeff (approver, via the carrying PR's own merge Y A-46, not a delegated merge) · Proposer: build lead (Opus)
- Item / step: M5 · W1-40 · Sources: prereg T3 (Order of work steps 3-4, void 1), `prereg/COMMON.md` ("in the kill-log"), CONTRIBUTING Seal rule 2(b) and 3, `docs/roadmap.md` stages 5-6, `docs/frontier/design.md`

## Context

T3 freezes the frontier, including its P90 rule, by hash before any T3(1) grid configuration is simulated; a hash is "in the kill-log" when an ADR merged to `main` quotes it. Steps 1 and 2 are done: T3(0) passed 66 of 66 (#106, receipt `e7373371…c22d2a`) and the grid code and list are on `main` (#107). The frontier merged in #103 and has not changed since.

## Decision

The frontier is `src/bindline/frontier/*.py` at `main` 8780905, three files:

- `06af91c6877e61f23813b964764b77bbfe6f0c00a92289891cb4179fc88b88b5  src/bindline/frontier/__init__.py`
- `208ffd876803fd8172758396f3bca08de5e9760df9fd5d42487c11d6cfed9a34  src/bindline/frontier/model.py`
- `be7deff15d4546d2293060522e36f9109552802c5e7f5793054d30abf732ac78  src/bindline/frontier/spike.py`

Its hash, the SHA-256 of `sha256sum src/bindline/frontier/*.py` run at the repository root (`tools/t3/grid.py`, `frontier_hash`), is **7e0129d90a637438c6541f154f3a13a83b62c07c28b3560e013d41d723dfbe16**. The T3(1) grid may run once this ADR is on `main`; its runner refuses unless an ADR quotes the current hash and HEAD is on `origin/main`.

## Consequences

- Any change to a frontier file changes the hash, and the grid runner then refuses: a change before the grid runs needs a new freeze ADR; a change after it voids nothing already scored, but the new code is untested and unused by T3(2), T5 and gate check 8 until an amendment (COMMON §6) tests it.
- The per-service limits table for `validated(pool, limits)` is T3(1) output, not frontier code, and is outside this hash. Revisit if T3(1) fails (K4: the project continues on the validated region).

## Alternatives considered

Hashing the whole repository at a commit: it would change with every unrelated PR. Hashing only `model.py`: the P90 rule under a spike is in `spike.py`.

## Hours estimate 10 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
