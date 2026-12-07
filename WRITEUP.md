# Bindline write-up

This is the longer read after `README.md`. It says what the tool is for, what it checks, what the tests found, and what it cannot do. Every number below comes from a file in this repository, named beside it.

## Tool card

Format after Mitchell et al., "Model Cards for Model Reporting".

- **Details.** Version: the freeze commit that ADR-0037 names. Date: 2026-12-02. Owner: the repository's author. Licence: Apache-2.0 (ADR-0007). Status: pre-release, published as an export of the private build record (`PROVENANCE.md`).
- **Intended use.** Checking AI-savings claims in a workforce or budget plan against evidence cards, before the plan is submitted. For each claim the gate says supported, flagged or blocked, and for each block what evidence would clear it (`docs/gate/design.md`, G-4).
- **Users.** FP&A and internal audit, with HR as co-owner (`docs/product-direction.md`).
- **Out of scope.**
  - It is not a layoff calculator.
  - It makes no decision about an individual or a vacancy. It reads aggregate cells only, with a closed set of columns and none for a person (`README.md`).
- **What the gate checks.** G-02 is the check that blocks a load-bearing claim with no live LAB or FIELD card. Overall it checks a card's form, dates, grade, signature and task class. It checks that a signature is present, dated and not in the claim owner's role.
- **What it does not check.** The measurement behind a card. A live LAB or FIELD card of the claim's task class clears the evidence block (G-02) whatever its measured values are: the gate never compares a card's measured effect with the size of the claim it supports, so sizing a claim against its card is the reviewer's job. A signature is recorded, not authenticated: its signer and role are whatever the card says (`docs/guide/concepts.md`, the para that starts "The gate checks a card's form").
- **Not legal advice.** Nothing here says a law or regulation is met or covered. The gate makes no claim about any law.
- **Test results.** In the next section, each with its `RESULTS.md` line and receipt.
- **Evaluation data.** Synthetic plans and cards, planted defects, and a public open-source field panel for T1. Seeds are as `RESULTS.md` gives them: 0 to 29 for T3(0) and T3(1) [r:t3-t31-20261106t230424z]; 100 to 129 to calibrate and 200 to 229 to score T3(2) [r:t3-t32-scoring-20261108t181221z]; 7101 to 7150 for T6(i) run 1 [r:t6i-20261201t004131z] and 7201 to 7250 for run 2 [r:t6i-20261203t230106z].
- **Ethical considerations.** A claim the gate wrongly shows as supported can drive a workforce decision, and a person may be named in a cell code (R-11 below). The gate cannot tell either case apart from a correct one. Humans own the decision.
- **Known failure modes.** The "Known limits" section below.

## What was tested and what happened

The tests were pre-registered under the tag `prereg-v1` and its amendments. The outcomes below are as `RESULTS.md` has them.

| Test | Outcome | Deciding numbers | Line and receipt |
|---|---|---|---|
| T3(0) | pass (check) | 66 of 66 cases pass, against closed forms and Little's law | `RESULTS.md` line 7; [r:t3-t30-20261103t182930z] |
| T3(1) | fail | 118 of 192 configurations within both tolerances; a pass needs 173 | line 8; [r:t3-t31-20261106t230424z] |
| T3(2) | fail | 6 of 12 scoring pools covered; a pass needs 11 | line 9; [r:t3-t32-scoring-20261108t181221z] |
| T1 | fail | change in mean error, capacity model (the "frontier") minus additive baseline. y1 is PRs merged in a month, +0.332 merges [-0.051, +1.023]. y2 is the median time to merge, +12.21 h [+1.16, +28.23]. A pass needs both below 0 and both upper bounds below 0 | line 10; [r:t1-20261111t131340z] |
| T6(i) | pass (check) | 40 of 40 planted defect plans caught; 0 false blocks, 0 false flags | line 16, run 2 at the freeze-candidate code; [r:t6i-20261203t230106z] |
| T4 | pass (check) | median 0.1211 s against 10 s; outputs byte-identical across 6 runs in two clones and equal on a second machine | line 19, the re-run at the freeze commit; [r:t4-runner-20261203t235237z] [r:t4-machine-20261205t163250z] |

T2, T5, T6(ii) and T7 were cancelled by amendment A-0006 (`prereg/amendments/A-0006-gate-first-scope.md`), which is neither a pass nor a fail (the four rows of `RESULTS.md` for those tests). T5's sealed files were never opened.

T3(0), T4 and T6(i) are checks, not evidence (`prereg/COMMON.md` §3) [r:t3-t30-20261103t182930z]. T4 checks that the quickstart runs fast and reproduces. T6(i) checks the project's own code against its own planted defects. Neither T4 nor T6(i) shows the gate works on real plans. The three failures are tests that could fail and did.

Both were re-run after the gate changes (ledger row R-5, below): T6(i) as run 2 [r:t6i-20261203t230106z], and T4 at the freeze commit [r:t4-runner-20261203t235237z].

## What the product is now

The product is the gate first (A-0006, ADR-0035). Sizing is the additive baseline (ADR-0026). The capacity model failed T1 and T3, so neither the quickstart rules nor `templates/rules/` carry a queue check. Sizing through a shock is outside the plan (ADR-0024).

The queue checks G-04 and G-08 stay in the code as optional rules. G-04's reason says a pool is in, or within a band of, the falling region; G-08's says it is outside the region T3 validated. Neither says the model failed, so this document does (ADR-0035). T6(i)'s test rules carry G-04 as a flag, and its class 4 was caught by it (`tools/t6/rules/t6.toml`, the T6(i) rows of `RESULTS.md`) [r:t6i-20261201t004131z] [r:t6i-20261203t230106z].

## Cards

- Every committed card is synthetic (`is_synthetic: true`), including the four in the quickstart (ADR-0034).
- No measured LAB or FIELD-OSS card exists (ADR-0034).
- A synthetic card still clears the evidence block (G-02, above). The output labels such a claim "Supported only by synthetic cards" and `receipt.json` lists the synthetic cards. Only the check G-12 blocks or flags that claim. The production rules folder, `templates/rules/` (PR-251), carries G-12 and G-11 and is the one to start from. The quickstart's rules are a demo and carry neither.
- An organization's own cards come from the evidence-card kit (`docs/kit/README.md`).

## Known limits

These are the red-team ledger's "list" rows (`docs/killlog/red-team-ledger.md`) and the limits `docs/gate/red-team-fixes.md` names.

- **R-9: as-of is chosen by the caller.** Moving `--as-of` earlier removes an expired-card block. The gate cannot tell a true date from a chosen one.
- **R-10: T2's cancellation.** T2 was cancelled after H1, the first of its three hosted-CLI checks (the CLI adds no text beyond framing), failed as written: the CLI added text the caller did not write, as its probe showed. K2 is the kill rule that fires when T1 and T2 both fail, and the frozen text counts a T2 that cannot be evaluated as a fail for it. `RESULTS.md` and A-0006 do not say that H1 failed; ADR-0034 records it.
- **R-11: cell codes can name a person.** A cell coded `J.Smith` is accepted. The closed columns keep identity out, and the gate does not detect it (`docs/gate/design.md`, G-1).
- **Baseline and headcount are the author's own figures.** A claim is held to its cell's baseline and, in FTE, its headcount, so the author can raise them to pass.
- **V-17 catches only crude placeholder hashes.** V-17 is the card rule that refuses them. A made-up hash that looks random passes on a card that is not synthetic.
- **A second role can be declared for the same people.** A claim's owner can then sign its own evidence.
- **Synthetic cards place pools.** This matters only for G-04 and G-08, which neither the quickstart rules nor `templates/rules/` carry.
- **The override rules were not probed.** Pass one read them (`docs/gate/kit-and-audit.md`, B2) and did not exercise them.

The first red-team pass logged twelve rows. As the ledger reads (marked in PR-253 and PR-254):
- R-1 to R-4 are fixed (PR-248, PR-249, PR-251).
- R-7 is addressed by PR-252.
- R-8 and R-12 are fixed (PR-253, PR-246).
- R-6 is fixed by ADR-0035.
- R-5 is fixed (PR-265), below.
- R-9 to R-11 are listed above.

**R-5, fixed.** T6(i) re-ran as run 2 at `33a1ffb`, after the gate changes, and passed 40 of 40 (ADR-0036) [r:t6i-20261203t230106z]; run 1, at `0532241`, stays in `RESULTS.md`. T4 re-ran at the freeze commit `b0e8ba3` (ADR-0037) and passed, with the second machine's hashes equal to the runner's [r:t4-runner-20261203t235237z] [r:t4-machine-20261205t163250z]; its first logged run and final run stay in `RESULTS.md`.

## How an organization would adopt it

This is a proposal, not evidence. Nothing here has been piloted.

- **Control.** The blocked-claims report becomes a required attachment on the controller's plan-submission checklist. The controller's team holds the rules folder, the card folder and the as-of date, and internal audit checks the receipt's hashes against the approved rules and cards.
- **Sponsor.** The controller or the internal-audit lead.
- **Pilot.** Its length is a proposal, to be set with the sponsor.
- **Adjudication.** Internal audit rules on every reversed block.
- **Cards.** The organization builds its own measured cards with the kit before the pilot starts.

## Reproduce

```sh
uv sync --locked
uv run bindline check examples/quickstart/plan.csv --cards examples/quickstart/cards \
  --rules examples/quickstart/rules --as-of 2026-12-01T00:00:00Z --out out
```

It prints one line and exits with code 20, which means at least one block. The T4 runner receipt of the freeze commit `b0e8ba3` records that exit code [r:t4-runner-20261203t235237z]. The line says "blocked", counts eight findings, and says one claim is supported only by synthetic cards, as `README.md` describes.

Open `out/blocked_claims.html` first. `docs/guide/quickstart.md` explains each of the eight findings.
