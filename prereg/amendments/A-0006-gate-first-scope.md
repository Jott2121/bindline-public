# A-0006: gate first; T2 and T5 cancelled, T6(i) without M9, T4 on the gate quickstart, T6(ii) and T7 conditional, deployment task classes

- **ID:** A-0006 · **Amends:** `prereg-v1` (commit `a3f666d6d9bc289fef2a9773a6508538db18b803`, ADR-0010), as amended by A-0001 to A-0005 (`prereg-v1-a1` to `prereg-v1-a5`; ADR-0015, ADR-0016, ADR-0018, ADR-0021, ADR-0028) · **New tag:** `prereg-v1-a6`
- **Date (UTC):** 2026-11-16
- **Proposer:** the build lead (Opus), on Jeff's decision of 2026-11-16, verbatim: "yes go gate first, draft the amendment and rules". The decision followed Fable's review of the whole project, which reached the same plan independently.
- **Refute-first review:** Fable. Fable writes its review outside the repository, and the operator posts it on the PR that carries this file before the merge. The follow-up PR that records the tag commits it under `prereg/reviews/`. No tag `prereg-v1-a6` is signed without it.
- **Approval:** Jeff's HIGH-STAKES Y on request A-92, quoting this file's final head, as the merge approval of the PR that carries it. Y A-90 and Y A-91 approved earlier drafts that Fable did not sign, so both lapsed. Jeff then signs `prereg-v1-a6` on the merge commit on his Mac (`prereg/README.md`, Amend).

Tests affected: T2, T4, T5, T6, T7

## Reason

Three tests have failed: T1 (K3, ADR-0026), T3(1) (K4, ADR-0022) and T3(2) (ADR-0024). The queue frontier that T5 would size with failed the field backtest and both simulation tests.

The gate (M8) does not depend on the frontier. Its evidence, reconciliation and cell checks are built, and a reader can run them from the README (#187, #188). No reader outside the project has yet seen it.

What remains of the plan is mostly research whose outcome changes little in the product:
- **T2.** Its LAB cards cover two synthetic task families that clear no claim in a real plan. A T2 pass would make a concentration check possible, but none is built, and the gate's checks do not read model families (`docs/product-direction.md`, row 23).
- **T5.** It decides only whether the queue framing survives K9, and T1 has already failed.
- **T6(ii) and T7.** Both need the M9 generator. T6(ii) also needs an adversary from outside the Claude model family.

The hour log holds 71.2 charged hours through 2026-11-15 against a 120.5-hour Must budget (RM §3), and M7 stands at 30.2 hours against its 12. Jeff chose to put the remaining hours into the gate, its cards and its first readers.

This amendment records that choice where it touches the frozen protocols. No hypothesis, threshold, PROPOSAL value, seed or blinding rule of a test that still runs is changed, except T4's demo and inputs (Change 4), which this file states before and after.

## Change 1: T2 is cancelled

- **Before:** T2 (`prereg/T2-common-mode.md`, as A-0002, A-0004 and A-0005 amend it) runs as specified.
  - T2 line 111: "**Fail →** the concentration rule is removed from the gate, and cards report ρ uncapped."
  - T2 line 112: "**Fail with T1 failing → K2** (COMMON §7). A not-evaluable T2 counts as a fail here."
  - COMMON §7, K2: trigger "T1 **and** T2 fail"; consequence "Pivot: stop the worked example after the gate core; ship the gate, the cards and two published nulls".
- **After:**
  - **What stops.** T2's scored run never takes place. The scored item set is never drawn, and no model is called on a T2 item, development or scored.
  - **Its outcome.** T2 is published as **cancelled** (COMMON §3): neither pass nor fail, and no evidence for or against H1. Its RESULTS line names the development, smoke and CLI receipts listed under "Data seen", and states that no scored data exists.
  - **T2 lines 111 and 112 do not apply.** No concentration rule exists to remove, and no T2 card is issued.
  - **K2 does not fire.** COMMON §5 says K2 cannot fire on a cancelled test.
  - **K2's consequence is applied by Jeff's decision, recorded here:** stop the worked example after the gate core, and ship the gate, the cards and the published nulls (T1, T3(1), T3(2)). The RESULTS lines and the record of this amendment say that this was a decision, not a fired rule.
- **Read as.** K10 was decided at the smoke test and is unchanged.

## Change 2: T5 is cancelled

- **Before:** T5 (`prereg/T5-break-even-utilization.md`, as A-0001 and A-0002 amend it) runs after its setting.
  - T5 line 235: "A T5-only fail is a reframe, not a kill. If T5 fails and T1 fails, **K9** applies (COMMON §7)."
  - T5 line 236 makes T5 not evaluable if K6a fires and T5(b) is not run.
  - COMMON §7, K9: trigger "T5(a) or T5(b) fails **and** T1 fails"; consequence "Retire the queue framing publicly; the project becomes an evidence-and-reconciliation gate on additive plans".
- **After:**
  - **What stops.** T5 is cancelled (COMMON §3): neither pass nor fail. Its setting never starts, and no M9 parameter file is built for it.
  - **What stays sealed.** The anchor file and the fallback file stay sealed and unread, and are never revealed. Organization seeds 5001–5050 stay unused and reserved.
  - **Its RESULTS line** reads "cancelled (A-0006): setting never started, seals unopened".
  - **T5 lines 235 and 236 do not apply.**
  - **K9 does not fire,** since COMMON §5 says K9 cannot fire on a cancelled test.
  - **K9's consequence is applied by Jeff's decision, recorded here:** the queue framing is retired publicly, and the project is an evidence-and-reconciliation gate on additive plans.
  - **K3, fired by T1 (ADR-0026), stays fired.** The gate's queue-region check is a FLAG.
- **Read as.**
  - The queue-region checks G-04 (FLAG under K3) and G-08 (FLAG) stay in the gate's code as optional rules. The project's shipped default rule sets leave them out.
  - The rules file that T6(i) freezes is not the shipped default: it must include G-04 at FLAG, so that class 4 can be caught (T6 lines 16 to 20).
  - A-0001's rule that the T5 step-9 ADR is merged before any M9 code lapses, because the T5 setting never starts. M9 code may then be written only as Change 5 allows.

## Change 3: T6(i) starts without M9

- **Before:** T6 line 5, as A-0002 words it: "T6(i) once the M8 gate core is logged and the M9 generator runs the S and M presets. For T6(ii), the adversary is pinned before generation, its plans are generated once the M9 generator runs the S and M presets, and they are scored after that."
- **After:** "T6(i) once the M8 gate core is logged and T6(i)'s own defect-plan generator (Data, T6(i)) is committed. For T6(ii), if A-0006 Change 5 allows it, the adversary is pinned before generation, its plans are generated once an ADR logs that the M9 generator runs the S preset from its seeds (its base organizations are S-preset organizations, line 68), and they are scored after that."
- **Read as.** T6(i)'s generator is separate from M9 (`docs/gate/design.md`, G-6). Its design, counts, seeds 7101–7950, threshold, the K3 reading of class 4 (line 19), K5 and the four invariants are unchanged.

## Change 4: T4 checks the gate quickstart demo

- **Before:**
  - T4 checks "the demo of the S and M presets" (T4 line 8). Its inputs are "the S and M presets, generated from the demo's own seed `1001`" (line 29). Its required files include, "for the worked-example demo also the Bridge table and the Register" (line 43).
  - T4's final run, as A-0002 words line 4, comes "once T5 and T6(ii) are logged". Its first logged run comes "once the first pass of the worked example runs the M preset".
  - The second machine of line 51 is "the bot's box". ADR-0013 records that there is no box; T3 ran on the cloud session VM.
- **After:**
  - **T4 checks one demo, the gate quickstart, whether or not M9 is built.** Change 1 stops the worked example, so the S and M demos of lines 8 and 14, which are worked-example demos, are never built and never checked.
    - **Command:** one command named in `README.md`, committed before T4's first logged run.
    - **Inputs:** the plan, cards and rules committed under `examples/quickstart` at the commit under test. No seed and no generated preset.
    - **Threshold:** its median runtime is below 10 s (line 20, the S budget), and line 22 to line 24's conditions hold.
    - **Required files:** `blocked_claims.csv`, `blocked_claims.html` and `receipt.json`.
    - **Line 21 (the M demo)** and line 43's worked-example files do not apply.
  - **Timing.** T4's first logged run is its first run under this file. Its final run comes once T6(i) is logged, and T6(ii) and T7 are each logged or cancelled.
  - **The second machine.** Every mention of the bot's box in T4 (lines 24, 40, 51, 65 and 82) reads as the cloud session VM, as for T3 (ADR-0013). Its output hashes must equal the runner's, and this is decisive.
- **Read as.**
  - The reference machine (line 38), the two clones, five timed runs, the hash comparison of every output file, the void conditions and the allowed deviations are unchanged.
  - The runner is a GitHub-hosted job, so T4 runs only when Actions minutes allow.
  - K6′ still runs when T4's first run is logged, and T1's A1 slot is decided there (A-0002).

## Change 5: T6(ii) and T7 run only by a decision made before T6(i) runs

- **Before:** T6(ii) (T6 lines 11, 21, 25 and 35, and "T6(ii): the defect and the adversary") and T7 (`prereg/T7-calibration-check.md`) run as specified, after M9 runs the S and M presets.
- **After:**
  - **Jeff's decision.** Before T6(i)'s first run starts, Jeff logs one `jeff-approval` hour row that decides, with a reason, whether M9 is built and T6(ii) and T7 run.
  - **If they run:** M9 is built for them. T6(ii) runs as frozen, as Change 3 times it. T7 runs as frozen, once an ADR logs that the M9 generator runs the S and M presets from their seeds.
  - **If they do not:** each is published as cancelled (A-0006), neither pass nor fail, and M9 is not built.
  - **The decision is final.** It is not revisited after T6(i)'s outcome is known.
- **Read as.**
  - T6(ii)'s base organizations are S-preset organizations (T6 line 68), so it can run if K6a fires (Change 6).
  - If K6a fires, M9 builds the S preset only. T7 needs both presets for its start and its pass, so it is then cancelled, even if Jeff decided that it runs.
  - An adversary from outside the Claude model family that costs money still needs Jeff's Y (CONTRIBUTING).

## Change 6: K6a runs at this amendment

- **Before:** K6a runs "when T1 and T2 are both logged" (A-0002). If more than 15% over, "Before more M8 work, M9 drops to S only (T5(b) then reported as not run)".
- **After:**
  - **When it runs.** K6a runs when `prereg-v1-a6` is pushed, on ADR-0006's rule and the roadmap's sides, with T2 counted as cancelled. It fires only if the research spine is more than 15% over.
  - **If it fires,** M9 drops to S only, if M9 is built at all. The T5(b) clause is moot, because T5 is cancelled.
  - **If it does not fire,** nothing changes.
- **Read as.** K6′ (T4's first logged run) is unchanged.

## Change 7: deployments may add task classes

- **Before:** `vocab/task_class.yaml` is a closed list, frozen under `prereg-v1`, and changing it is an amendment. The gate reads only its five classes (`src/bindline/cards/model.py`, `TaskClass`: `recon.faulted`, `testgen.mutant`, `oss.pr-review`, `ticket.triage`, `doc.drafting`).
- **After:**
  - **The frozen list stays closed.** It is the task-class list for T1–T7 and their cards and fixtures, and `tests/unit/test_vocab_sync.py` keeps checking it.
  - **A deployment may add its own classes.** It may declare further task classes for its own plans and cards, in its own rules folder, outside `prereg/` and `vocab/`. Each declared class states whether it requires a sampling protocol.
  - **Their cards are limited.** A card of such a class may be graded LAB, FIELD or PRIOR, never FIELD-OSS, and the version-unknown rule (COMMON §4) applies to it.
  - **No test uses them.** No such class is used in any T1–T7 run, card or fixture, and no test result is reported for one.
- **Read as.** The code that reads deployment classes is ordinary gate work under D4. It must leave every T1–T7 run reading the frozen list only.

## What this amendment does not change

- **The tests that still run.** No hypothesis, threshold, PROPOSAL value, seed, item set, adjudicator, exclusion, void condition, blinding rule or role changes, except T4's demo, inputs, timing and second machine (Change 4).
- **T1 and T3.** Their results and lines are unchanged.
- **T6(i).** Only its start (Change 3) changes.
- **Kill rules.** K1, K3, K4, K5, K6′, K7, K8 and K10 are unchanged. K2's and K9's rows are not edited; their consequences are applied by decision (Changes 1 and 2).
- **COMMON.** Two changes only:
  - §7's K6a timing;
  - "cancelled", which §5 defines for K1. A-0006 extends it to T2 and T5, and to T6(ii) and T7 when Change 5 or Change 6 cancels them. On each, as on K1, a cancelled test is neither pass nor fail, and K2 and K9 cannot fire on it.
- **Frozen files.** None is edited (COMMON §6).

## Data seen before amending

- **Results.** `RESULTS.md` (SHA-256 `c5a57a04cf728f41a724da18c00c0222f67731b058e38cbc045b8cbbc9c16133`) holds the T3(0), T3(1), T3(2) and T1 lines.
- **T2: no scored data.** The scored item set has not been drawn.
  - **Seen:** the development set and the smoke receipts that A-0005 lists, with the hashes it gives.
  - **The pins, as they now stand:** `data-manifests/t2/local-models.json`, `9132e5f9f60e8078f1773c5d46d11250bac8ac1a1ce9d1b01b6bbb98895977ff`, changed since A-0005 in 6ae2b60.
  - **The probe receipts:**
    - `data-manifests/t2/cli/probe-20261112T230410Z.json`, `85874d484dcb1ba5ad18a882489245a01e9e36284e9352c4d701d2b50ce91910`;
    - `probe-20261112T232328Z.json`, `d0d914acccbf815face40dc47c779d3f67999302f25b5c5b99118003f22a6b9b`;
    - `probe-20261112T232359Z.json`, `3dbca0e12916087c67029a4323f178aa8740b8157c9486e58e6731704dc99a02`.
  - **The capture receipts:**
    - `capture-20261115T150843Z.json`, `a6cbf0e9ed7665166ef766652839fc01cd11fdf6e8ba1228bc2f5c346ce4907a`;
    - `capture-20261115T210423Z.json`, `51115bb3bd04e3f7d43e7b6979f95c06c3945eeb7a6f1355556bd9c30312c8b4`.
  - **Items:** the probe and capture calls sent the CLI fixed non-item prompts only. No Claude tier has been called on any T2 item. The two local models ran development item 000 of each family only, in the smoke runs that A-0005 lists.
- **T5: none.** The setting never started, and no anchor, fallback, SLO or prior text has been opened.
- **T4, T6 and T7: none.** No run of any has taken place. No T6 seed has been generated, and no M9 code exists.
- **The gate:** its development fixtures and the synthetic quickstart (`examples/quickstart`), all hand-built or at seeds below 5000.

## Primary or secondary

Every change is made before any scored run of T2, T4, T5, T6 or T7, so under COMMON §6 each is the primary rule once `prereg-v1-a6` is signed and pushed. Until then the protocols read as `prereg-v1-a5` has them. The runner guard refuses scored runs of every test this file affects (T2, T4, T5, T6 and T7) while this file is on `main` without its tag.
