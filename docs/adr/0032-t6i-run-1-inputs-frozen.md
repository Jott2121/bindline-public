# ADR-0032: T6(i) run 1's inputs are frozen by hash

- Status: Proposed (merges on Jeff's Y A-98, given in advance on 2026-11-20 and confirmed on this PR's head)
- Date (UTC): 2026-11-21 · Deciders: Jeff (approver, Y A-98) · Proposer: build lead (Opus)
- Item / step: M8 · W1-40 · Sources: `prereg/T6-gate-acceptance-and-adversarial.md` (Threshold, Data), `prereg/COMMON.md` ("in the kill-log"), A-0006 Changes 3 and 5, `docs/t6/t6i-generator-design.md`, ADR-0026 (K3), ADR-0022 (T3(1)'s empty region)

## Context

T6(i) requires, before a run, that its seed list be committed with its hash in the kill-log, and that the mapping from its four invariants to their test ids be committed and hashed there too. Its rules file is frozen by hash before the run. A hash is "in the kill-log" when an ADR merged to `main` quotes it. The generator, its pinned registry and rules folder (#204), the runner (#205, #208) and the T4 tooling (#209, #210) are on `main`; T6(ii) and T7 are cancelled (#206; Jeff's A-0006 Change 5 decision is hour row H-20261119-jeff-03, its reason H-20261119-jeff-04). Jeff approved letting Actions bill minutes before the 2026-12-01 reset (Y A-100), so the run need not wait for it.

## Decision

**The M8 gate core is complete** (A-0002: "the M8 gate core is logged" counts when an ADR records it complete; A-0006 Change 3 starts T6(i) on that and its committed generator). The gate's build order (`docs/gate/design.md`, G-7) is merged step by step:
- step 1, the plan parser and refusals (#70);
- steps 2a and 2b, the workbook reader and `bindline import` (#79, #81);
- step 3, the card registry, rules and task map (#72), and G-01, G-02, G-03, G-05, G-07 and G-09 (#74);
- step 4, `bindline check` with `blocked_claims.csv`, the receipt and exit codes (#76), the invariants at 200 examples (#77) and the HTML headline (#78);
- step 5a, G-06's G-02 half (#80), and 5b, the frontier interface, G-04, G-08 and G-06's G-04 half (#98);
- step 6a, the adapter onto the frozen frontier (#111), and 6b, the invariants with reviewer pools (#117).

The roadmap's "done when" for M8 (stage 9) holds on `main`, each part covered by tests that pass in the local loop:
- checks 1 to 8 (G-01 to G-08), the blocked-claims CSV and HTML, and receipts: `tests/unit/test_gate_checks.py`, `test_gate_run.py`, `test_gate_headline.py`;
- the gate blocks the expired and PRIOR-only fixtures, citing rule, card, grade and expiry: `test_quickstart.py` (QS-02) and `test_gate_checks.py`;
- exit codes: `test_gate_run.py`;
- ADR-0003's import check: `test_gate_import.py`.

Step 7, the T6(i) generator, is #204, with its runner in #205 and #208.

Run 1 uses these inputs, each hashed with `sha256sum`:

- **The seed list:** `tools/t6/seeds/run-1.txt`, seeds 7101 to 7150 (run k = 1, j = 1 to 50), committed in this PR: **62bcfc8ef761df200b9d76f8828e28ad46186b08a2f96d0267e27f540d5367fc**.
- **The invariant mapping:** `docs/gate/invariants.md`: **dd8b3589ec1e4211656d64a35d42facebf4d26f0b15e9815c8bc69e622eff0ef**.
- **The rules folder:** `tools/t6/rules/`, the SHA-256 of `find rules -type f | LC_ALL=C sort | xargs sha256sum`, run in `tools/t6`: **66a731de2f5cccc2046cdc16ff2d139ab27dfad64ffd01b054fc6bb4cfc5f25b**. Its rules file is `t6.toml`: `237e4b03e535cf0913265c4992a7a0fd1c56f4c250ff61d18378b3b2860059de`.
- **The registry:** `tools/t6/registry/`, hashed the same way: `cffe6f331282262bf545513bea0b80c1545b7705128514b71185d45fb6417e05`.
- **The generator and the runner:** `tools/t6/generate.py` `700db7cf04650e0576ae55dfade93c46ef1e34230ba2f090f4ddce337831988e`; `tools/t6/run.py` `63c82ec19af98857c63fe6ae69e1d0ce2a7d9b769e888c555346377adb97bda0`.

**G-08 and G-10 are not in the rules folder** (design, Question 1). G-08 flags every claim-carrying pool, because T3(1)'s validated region is empty (ADR-0022), so with it every clean plan with a claim pool would carry a false flag. The frozen T6 file fixes no rule list, and A-0006 Change 2 makes G-08 optional, so no amendment is needed. G-10 is product work that postdates T6. The run's RESULTS line repeats this.

**Order of the run,** after this ADR merges and before any other merge to `main`:
1. A hand-started CI run (`ci.yml`, `workflow_dispatch` on `main`) at the merge commit, whose job log carries step "Gate invariants: example counts (T6)". The lead or Jeff starts it under Y A-100, which lifts CLAUDE.md's "start no Actions run" for these runs.
2. On a clean checkout of that commit: `uv run --locked python -m tools.t6.run --seeds tools/t6/seeds/run-1.txt --work <new folder> --ci-log <that job's log> --ci-run <its URL>`. `--work` and the saved CI log lie outside the checkout, since the runner refuses any untracked file under `src`, `tools/t6` or `data-manifests/t6`. The runner calls the runner guard first, refuses a CI log of another commit, and writes `data-manifests/t6/t6i/<utc>.json` before the first plan is gated.
3. The receipt and its CI log are committed, and the outcome goes into `RESULTS.md` through the usual Y. The receipt records each file's own hash; the RESULTS review recomputes this ADR's aggregate hashes from them.

## Consequences

- A change to any hashed file before the run needs a new freeze ADR. After the run it voids nothing already scored, and a later run uses the next seed block (run 2 is 7201 to 7250).
- Seeds 7101 to 7150 are used once this ADR merges and the runner writes its receipt, whatever the outcome. A refusal before the receipt is written uses no seed.
- A T6(i) fail is fixed in the gate and rerun on fresh seeds; a second fail triggers K5 (COMMON §7).

## Alternatives considered

Waiting for the Actions reset on 2026-12-01: it costs only calendar time, and Jeff chose to spend instead (Y A-100). Running the invariants locally: T6's Threshold requires them green in CI, with the CI log in the receipt.

## Hours estimate 20 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
