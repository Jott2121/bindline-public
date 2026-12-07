# ADR-0023: The T3(2) shock buffer is frozen by hash

- Status: Accepted (merged on Jeff's Y A-50)
- Date (UTC): 2026-11-08 · Deciders: Jeff (approver, via the carrying PR's merge Y A-50; not a delegated merge, since this ADR gates the scoring pools) · Proposer: build lead (Opus)
- Item / step: M6 · W1-40 · Sources: prereg T3 (Order of work step 5, void 2), `prereg/COMMON.md` ("in the kill-log"), ADR-0020, ADR-0022, `tools/t3/shock.py`

## Context

T3 step 5 fits the shock buffer on the nine calibration pools only and requires the fitted a and b to be committed, with their hash in the kill-log, before any scoring pool is simulated (void 2). The calibration ran once from clean `main` `8acd01c` (tag `prereg-v1-a4`, frontier hash `7e0129d9…dfbe16`, ADR-0020) on 2026-11-08 at 18:05 UTC, seeds 100–129: `uv run python tools/t3/shock.py calibrate`. No other step-change shock has been simulated: the harness's tests ran none (#118, #119).

## Decision

The buffer is `data-manifests/t3/t32/buffer.json`, SHA-256 **7b065f4e9fd3bf9836a3b423c288003f830b78e359e24659185198ce725d909a**: a = −0.12583340081836983, b = 1.1326258219467717, s = 1.2, so buffer(step, c) = 1.2 × (a + b × (F_post − F_pre)). It names the calibration receipt `data-manifests/t3/t32/calibration-20261108T180537Z.json`, SHA-256 `f5c86955…74aa203` (pointer `receipts/t3-t32-calibration-20261108t180537z.json`). `shock.py score` may run the twelve scoring pools on seeds 200–229 only once this ADR is on `main`; it refuses unless an ADR quotes the buffer's hash.

## Consequences

- Any change to `buffer.json` changes the hash and `score` refuses; a refit is an amendment (COMMON §6), never a re-run of the calibration (the harness refuses a second fit).
- What the calibration shows, for the record only: the frontier's post-step P90 tracks the observed transient P90 (slope b ≈ 1.13, intercept a ≈ −0.13 time units); every pool cleared its window within the first horizon, with extensions of at most 10.6 units.
- T3(2) passes if at least 11 of the 12 scoring pools are covered (T3 Threshold); its result is logged in its own receipt PR and its RESULTS.md line.
- Revisit only if the scoring run cannot start (a refusal), never because of its outcome.

## Alternatives considered

None under the frozen rule: the buffer's form, the safety factor and the fit are pre-registered.

## Hours estimate 15 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
