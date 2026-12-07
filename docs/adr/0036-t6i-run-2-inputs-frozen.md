# ADR-0036: T6(i) run 2's inputs are frozen by hash

- Status: Proposed (merges on Jeff's Y A-111 on this PR's head). That Y covers both merging this ADR and starting run 2, a scored run on CONTRIBUTING's high-stakes list; the RESULTS line takes its own later Y.
- Date (UTC): 2026-12-03 · Deciders: Jeff (approver, Y A-111) · Proposer: build lead (Opus), drafted by a worker session on Jeff's Mac
- Item / step: stage 15 (freeze), red-team R-5 · Sources: `prereg/T6-gate-acceptance-and-adversarial.md` (Data, Threshold, Kill rule, Void 1, Reporting), `prereg/COMMON.md` §7 (K5), ADR-0032, `docs/killlog/red-team-ledger.md` (R-5), `docs/gate/red-team-fixes.md` (R-5)

## Context

T6(i) run 1 passed (40 of 40, 0 false blocks, 0 false flags) at `0532241` on seeds 7101 to 7150, with its inputs frozen by ADR-0032. Gate and card code changed after it: 13 commits from #228 to #259 touch `src/bindline/gate` or `src/bindline/cards` (`git log 0532241..2805c39`), among them the red-team fixes #248, #249, #251 and #259; #252 added a gate test (`tests/unit/test_gate_run.py`), and #248 changed tests that `docs/gate/invariants.md` names. Red-team R-5 therefore finds that run 1 is not of the code that ships. T6 requires fresh seeds for every run and voids a run that reuses one (Data; Void 1), so run 2 uses the next block ADR-0032 names, frozen by hash as run 1's inputs were. Jeff decided on 2026-12-03 that run 2 is run in a worker session on his Mac.

## Decision

Run 2 uses these inputs, each hashed with `sha256sum` exactly as ADR-0032 hashes them:

- **The seed list:** `tools/t6/seeds/run-2.txt`, seeds 7201 to 7250 (run k = 2, j = 1 to 50), committed in this PR, in run 1's format: **e2e5ff0256e1f8fbb92fa4ea7846c0ac14379bd7a2fe333eb77a26d1fb183ba8**. The runner's `check_seeds` returns k = 2 for it against run 1's seeds.
- **The invariant mapping:** `docs/gate/invariants.md`: **dd8b3589ec1e4211656d64a35d42facebf4d26f0b15e9815c8bc69e622eff0ef** (unchanged since run 1; the tests it names changed in #248).
- **The rules folder:** `tools/t6/rules/`, the SHA-256 of `find rules -type f | LC_ALL=C sort | xargs sha256sum`, run in `tools/t6`: **66a731de2f5cccc2046cdc16ff2d139ab27dfad64ffd01b054fc6bb4cfc5f25b**. Its rules file is `t6.toml`: `237e4b03e535cf0913265c4992a7a0fd1c56f4c250ff61d18378b3b2860059de`.
- **The registry:** `tools/t6/registry/`, hashed the same way: `cffe6f331282262bf545513bea0b80c1545b7705128514b71185d45fb6417e05`.
- **The generator and the runner:** `tools/t6/generate.py` `700db7cf04650e0576ae55dfade93c46ef1e34230ba2f090f4ddce337831988e`; `tools/t6/run.py` `bc69999f61c5df358945006973d733c987e094faaab45e78ae779a21868b2d31` (changed in #228 since run 1: how the CI log's example counts are cut out; a newline before a crash line; the receipt and the CI log copy are written through `write_new`, a temp file then a hard link, so an existing file is never overwritten; and the untracked-file refusal message is longer).

The rules folder, rules file, registry and generator are byte-identical to run 1's, so run 2 differs from run 1 only in the gate and card code, the tests the mapping names, the runner and the seeds. As in run 1, the rules carry no G-08 and no G-10 (ADR-0032), and G-11 and G-12 are opt-in and not named there (`docs/gate/red-team-fixes.md`), so run 2 does not exercise them. Class 4's expected action is FLAG under K3 (ADR-0026), as run 1's RESULTS line records. The run's RESULTS line repeats this.

**Order of the run,** after this ADR merges on Jeff's Y A-111, which starts the run, and before any other merge to `main`:
1. A hand-started CI run (`ci.yml`, `workflow_dispatch` on `main`) at the merge commit, whose job log carries step "Gate invariants: example counts (T6)". The lead or Jeff starts it.
2. On a clean checkout of that commit: `uv run --locked python -m tools.t6.run --seeds tools/t6/seeds/run-2.txt --work <new folder> --ci-log <that job's log> --ci-run <its URL>`. `--work` and the saved CI log lie outside the checkout, since the runner refuses any untracked file under `src`, `tools/t6` or `data-manifests/t6`. The runner calls the runner guard first, refuses a CI log of another commit, and writes `data-manifests/t6/t6i/<utc>.json` before the first plan is gated.
3. The receipt and its CI log are committed, the log gzipped with `gzip -n` as run 1's was (#216), with its pointer in `receipts/`, and the outcome goes into `RESULTS.md` through the usual Y. The receipt records each file's own hash; the RESULTS review recomputes this ADR's aggregate hashes from them.

**RESULTS.md:** run 2's line becomes the T6(i) result of record, the one of the code that ships. Run 1 stays in the record: T6 Reporting asks for one `RESULTS.md` line for each T6(i) run, published pass or fail, so its line is kept, marked run 1, and its receipt is unchanged. The RESULTS change takes its own Y. If run 2's outcome differs from run 1's, the change is reported, not fixed in place (`docs/gate/red-team-fixes.md`, R-5).

## Consequences

- A change to any hashed file before the run needs a new freeze ADR. After the run it voids nothing already scored, and a later run uses the next seed block (run 3 is 7301 to 7350).
- Seeds 7201 to 7250 are used once this ADR merges and the runner writes its receipt, whatever the outcome. A refusal before the receipt is written uses no seed.
- A fail is handled as ADR-0032's Consequences say: the gate is fixed and T6(i) rerun on fresh seeds; a second fail triggers K5 (COMMON §7, "T6(i) fails twice on fresh seeds"). Run 1 passed, so a run-2 fail is T6(i)'s first.
- R-5's T6(i) half is fixed when run 2's receipt and RESULTS line merge; its T4 half is T4's own re-run.

## Alternatives considered

Keeping run 1 as the result: it is not of the code that ships (R-5). An amendment for a rerun after a pass: none is needed, since T6 Data's run-k seed rule and Reporting's "each T6(i) run" already provide for further runs, and nothing frozen changes (k = 2 is inside the frozen k ≤ 9). Reusing seeds 7101 to 7150 on the new code: it voids the run (T6 Void 1). Running under the production rules folder (F-5) instead of run 1's: the T6 rules folder stays frozen at run 1's hash, so run 2 checks the changed code against the same rules, and a rules change would need its own freeze ADR.

## Hours estimate 20 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
