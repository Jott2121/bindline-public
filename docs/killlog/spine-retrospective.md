# Spine retrospective: M1 to M7

As of `main` at `e1ac60f`. This is the stage 8 line "the spine retrospective is written" (`docs/roadmap.md`, stage 8). It records what the research spine built, what the tests found, what it cost against its budget, and what it leaves open. It adds no result and changes no decision; every figure is quoted from the file named beside it.

## 1. What the spine set out to do

The research spine is items M1 to M7, roadmap stages 1 to 8 (ADR-0031 calls M1 to M7 "the spine"). M1 to M3 were the base: the frozen protocols, the card schema and validator, and the field panel. M4 to M7 were the tests that carried the hypotheses: a field backtest, an analytic frontier, a simulator check of it, and a common-mode test on model families.

The hypotheses, as the prereg files state them (`prereg/T1-field-backtest.md`, `T2-common-mode.md`, `T3-frontier-fidelity.md`):

- **T1, field backtest.** After a repository adopts coding agents, the frozen frontier predicts monthly merged PRs and monthly median time-to-merge more accurately than the additive baseline. Pass needs a negative change in mean absolute error (ΔMAE) on both metrics with both 95% upper bounds below 0.
- **T2, common mode.** On each task family, errors of two models from the same model family are more correlated than errors of models from different families.
- **T3, frontier fidelity.** T3(0) is a check, not a hypothesis: the Ciw oracle reproduces closed-form queueing results. T3(1): the frontier predicts the simulator's P90 wait within tolerance in at least 90% of a grid (173 of 192 configurations). T3(2): the frontier plus a fitted shock buffer covers the transient P90 wait in at least 90% of pools (11 of 12).

The kill rules that read these results are in `prereg/COMMON.md` section 7: K1 (T1's sample size), K2 (T1 and T2 both fail), K3 (T1 fails alone), K4 (T3(1) fails) and K10 (the local-model smoke test).

## 2. The seven items

Stage exit status is as ADR-0033 records it: stages 1 to 3, 5 to 7 and 9 exited; stages 4 and 8 did not. ADR-0027 and ADR-0031 record the earlier exits.

### M1 Foundations (stage 1, exited)

- **Built:** the blocked-terms scan with keyed digests (ADR-0008), the house vocabulary lint (ADR-0012), and pre-registration v1 frozen under the signed tag `prereg-v1`, tag time 2026-10-20T19:05:39Z (ADR-0010).
- **Result:** a frozen protocol set (COMMON, T1 to T7, ADR-0009, `vocab/task_class.yaml`) that was later changed only by six signed amendments (A-0001 to A-0006, `prereg/AMENDMENTS.md`).
- **Cost:** 694 minutes charged against a 360 estimate (ADR-0027).

### M2 Card schema and validator (stage 2, exited)

- **Built:** a schema with grades, expiry, receipt hash and sampling-protocol hash; the validator accepts 3 good fixtures and rejects 15 bad ones (`docs/killlog/status-wk01.md`, "M2 exit").
- **Record:** ADR-0009 (a version-unknown card caps at PRIOR) is the M2 rule frozen into `prereg-v1`. V-14 and the `Estimate.n` rule were carried to M8 by name.
- **Cost:** 46 minutes against 360 (ADR-0027).

### M3 Field panel (stage 3, exited)

- **Built:** AIDev pinned at a revision, a GitHub pull held outside git, and the eligibility funnel (ADR-0013).
- **Result:** 1,541 step-0 candidates became 146 eligible repositories, split 43 dev and 103 holdout (ADR-0017; RESULTS line 10). K1 did not bite: n = 146 is above the 100 that removes the underpowered label (T1, Threshold).
- **Record:** ADR-0013, ADR-0017; A-0001 Change 3 made committed files name repositories only by a keyed id (ADR-0015); A-0003 keyed the page hashes in the pull's manifest and dropped the licence column from the eligible list (ADR-0018).
- **Cost:** 464 minutes against 600 (ADR-0027).

### M4 T1 field backtest (stage 7, exited)

- **Built:** adapter, scoring module and a Mac-only runner; an unsealing record that fixes the code and tuned values by hash (ADR-0025).
- **Result:** one scored run on the holdout; T1 failed and K3 fired (ADR-0026).
- **Cost:** 308 minutes against 480 (ADR-0027).

### M5 Analytic frontier (stage 5, exited)

- **Built:** the frontier, three source files, frozen by hash before any T3(1) configuration was simulated (ADR-0020; hash `7e0129d9…dfbe16`). It has not changed since.
- **Result:** the object T1, T3(1) and T3(2) tested; no test of its own.
- **Cost:** 144 minutes against 420 (ADR-0027).

### M6 DES oracle, T3 grid and transient step (stages 6 and 7, exited)

- **Built:** the Ciw oracle harness, the T3(1) grid and the shock harness.
- **Result:** T3(0) passed 66 of 66 (RESULTS line 7). T3(1) failed and K4 fired (ADR-0022). The buffer was frozen by hash (ADR-0023) and then failed T3(2) (ADR-0024).
- **Cost:** 108 minutes at K6 and 125 at K6a, against 540 (ADR-0027, ADR-0031).

### M7 Lab harness and T2 (stages 4 and 8, neither exited)

- **Built:** the task-family generators, sandbox, prompt, development set and local-model harness (#52 to #63, #87); the smoke run that passed K10 on 2026-11-02 (#96, `docs/killlog/status-wk03.md`); two amendments declaring how the Claude tiers differ from the local models (A-0004, ADR-0021; A-0005, ADR-0028); a CLI probe and a capture runner.
- **Result:** the probe of 2026-11-12 passed H2 and H3 and failed H1 as written, since the CLI adds about 585 tokens the caller did not write (`docs/t2/hosted-cli-design.md`, "Probe results"). The probe also showed that `--effort low` had no shown effect on Haiku, so A-0005's own "Read as" failed closed (`docs/t2/hosted-cli-design.md`). Both captures of 2026-11-15 stopped, each with a `stopped` reason in its receipt (`data-manifests/t2/cli/capture-20261115T150843Z.json`, `capture-20261115T210423Z.json`; the design doc's "Decided after the probe, and the capture"). T2's scored run never took place; A-0006 cancelled it (RESULTS line 11, ADR-0030).
- **Cost:** 1,815 minutes against 720 (ADR-0031), the largest charged item on the spine.

### Why stages 4 and 8 did not exit

ADR-0033 (Context) records both:

- **Stage 4:** ADR-0027 left it open for its CLI checks. Nothing since resolves H1 (`docs/t2/hosted-cli-design.md`).
- **Stage 8:** it had no spine retrospective, which this file supplies, and no T2 cards, since T2 is cancelled (A-0006 Change 1).

Section 7 lists what stays open.

## 3. Results

All numbers are from `RESULTS.md`; ADRs give each rule's consequence.

| Test | Outcome | Deciding number | Kill rule touched |
|---|---|---|---|
| T3(0), line 7 | pass (check) | 66 of 66 cases pass: 41 closed-form, 25 Little's-law | none; a pass is not evidence for any claim (T3) |
| T3(1), line 8 | fail | 118 of 192 configurations within both tolerances; a pass needs 173; throughput within tolerance in 256 of 256; validated region empty for both service classes (8 of 16 at 0.50 in each) | K4 fired (ADR-0022) |
| T3(2), line 9 | fail | 6 of 12 scoring pools covered; a pass needs 11 | none; ADR-0024 says a T3(2) fail is not a K rule; the transient is declared outside the plan |
| T1, line 10 | fail | ΔMAE (frontier minus additive) on the holdout: y1 +0.332 merges [−0.051, +1.023]; y2 +12.21 h [+1.16, +28.23]; n = 146, n_h = 103, not underpowered | K3 fired (ADR-0026); K1 not triggered at n = 146 |
| T2, line 11 | cancelled, neither pass nor fail | no scored run; the scored item set was never drawn and no Claude tier was called on a T2 item | K2 did not fire; its consequence applies by Jeff's decision (A-0006 Change 1, ADR-0030) |
| K10 smoke test | passed | no RESULTS line; recorded as "passed K10 on 11-02 (#96)" in `docs/killlog/status-wk03.md` and as "K10 pass, #96" in `docs/t2/hosted-cli-design.md` | K10 not triggered |

Report-only numbers beside T1 (RESULTS line 10): the frontier against a reviewer-only null on y1, −17.89 [−23.15, −13.33]; A1 not computed (slot not taken, ADR-0033). The T6(i) and T4 lines (RESULTS lines 15 to 18) belong to M8 and are outside this table.

## 4. Hours

The budget of record is a 120.5 h Must total (ADR-0006; RM section 3.2, committed as `docs/plan/p3-rm-sections.md`). The three burn checks that touch the spine all ran, and none fired. Figures as the ADRs state them:

- **K6 (ADR-0027, 2026-11-11).** Budgeted 48.0 h (2,880 min); charged 1,887 min (31.5 h); 34.5% under; fires only above 20% over. M7 (323 min) was excluded because stage 4 had not exited.
- **K6a (ADR-0031, 2026-11-19; run at the push of `prereg-v1-a6` on 2026-11-16).** Budgeted 60.0 h (3,600 min), M1 to M7 plus A1 and A2; charged 4,091 min (68.2 h); 13.6% over; fires only above 15% (more than 4,140 min). If all 118 charged minutes of 2026-11-16 before the tag counted on the spine, 4,127 min, 14.6% over. The roadmap's "Burn checks" table gives the spine alone, M1 to M7, as 3.3% over.
- **K6′ (ADR-0033, 2026-12-01, as of #224's merge).** Budgeted 85.0 h (5,100 min); charged 5,321 min (88.7 h); 4.3% over on the roadmap's sides; fires only above 30% (more than 6,630 min). On the strictest reading, only items with logged work, 19.8% over. This is the last burn check.

Item-level overruns that the totals absorbed (ADR-0031, ADR-0033): M7 1,815 against 720; A2 486 against 60 at K6a and 811 against 60 at K6′; M1 694 against 360; M8 874 against 840. M2 to M6 and A1 were under their estimates. A-0006 gives the same picture from the hour log: 71.2 charged hours through 2026-11-15 against the 120.5 h Must budget, and M7 at 30.2 h against its 12.

## 5. What changed course, and why

Before the course changes, two process decisions shaped the spine: the roadmap went from calendar weeks to ordered stages by Jeff's decision (D5, ADR-0014), and A-0001 to A-0003 replaced dated wording and a data-handling detail before any scored run (ADR-0015, ADR-0016, ADR-0018).

1. **Gate first (ADR-0019, 2026-10-31).** An outside review of the product said most organizations hold no in-house measurements, so nearly every claim would be blocked, and that the work was weighted to coding while plan savings sit in back-office work. Jeff agreed to the lead's plan. M8 (the gate) starts after stage 2 and runs beside stages 3 to 8, so the product no longer waited on the studies. No frozen file changed.
2. **K4, then the buffer, then K3 (ADR-0022, ADR-0024, ADR-0026; 2026-11-07, 11-08, 11-11).** T3(1) failed and the validated region is empty. T3(2) failed the next day (ADR-0023 and ADR-0024 are both dated 2026-11-08) and the transient was declared outside the plan. T1 failed and the additive baseline became the default sizing. Each consequence was applied as pre-registered; the frontier stayed frozen, and G-04 dropped to FLAG.
3. **Product direction (ADR-0029, 2026-11-13).** With three results narrowing the capacity model, Jeff set the goal as an open-source evidence gate for AI-savings claims, adjusted at each result. Sizing is the additive baseline; the frontier is never the default (`docs/product-direction.md`).
4. **A-0006 (ADR-0030, 2026-11-16).** After Fable's review of the whole project, Jeff decided "yes go gate first, draft the amendment and rules". The amendment cancels T2 and T5 (neither pass nor fail), starts T6(i) without M9, reads T4 on the gate quickstart, makes T6(ii) and T7 conditional on a decision, moves K6a to the tag push, and lets deployments add task classes.
   - On 2026-11-19 at 15:22 UTC Jeff decided "cancel both": M9 is not built, and T6(ii) and T7 do not run (RESULTS lines 13 and 14). Stated reason (A-0006, Reason): the remaining research changed little in the product, and the hours went to the gate, its cards and its first readers.

## 6. Lessons

- **A failed test applied its consequence, and that was the design working.** K3 and K4 each came with a pre-registered consequence. ADR-0022, ADR-0024 and ADR-0026 each record "none under the frozen rule" as the alternative, and nothing was reopened. This shows the protocol was followed. What the tests show about the frontier is in the next two lessons.
- **T1: no advantage on y1, worse on y2.** On y1 the interval spans 0 (+0.332 [−0.051, +1.023]). On y2 the frontier was worse, with the interval wholly above 0 (+12.21 h [+1.16, +28.23]) in the primary view, though sensitivity (a) reaches −0.02 (RESULTS line 10).
- **T1's result rests on few repositories.** The two models' errors were equal in 100 of 103 repositories on y1 and 95 of 103 on y2, because below capacity they are one prediction. Of the rest, 6 were worse and 2 better on y2 (ADR-0026).
- **The dev run signalled the fail, not its direction.** The dev dry run gave ρ_pre median 0.081, 0 of 86 post months at or past capacity, y1 0 [0, 0] and y2 −0.373 [−1.011, 0] (ADR-0025). That is a fail under the strict rule, and Jeff chose to run as planned (Y A-54). The holdout's y2 then went the other way.
- **T3(1): the P90 rule is unreliable in both directions.** The misses were all in the P90 wait (ADR-0022). Lognormal service was over-predicted. Spike service was under-predicted at 0.50 and 0.90, with 7 large-pool over-predictions at 0.60 to 0.70. Throughput was within tolerance in all 256 configurations, but T3 calls that tolerance "a bookkeeping check, not evidence": without a spike it holds by identity (T3 line 85).
- **T3(2): the buffer failed both ways.** 3 pools were under-sized, the large pools at small steps: their steps are inside the calibration's range, but two of the three are at c = 34, a pool size outside it (T3 line 72). In all three, the negative intercept left F_pre + buffer below the observed P90: the unsafe direction. 3 were over-sized, the −0.35 step near utilization 0.98, beyond the calibration's 0.90 (ADR-0024).
- **What the failures mean for the gate.** The gate's blocks do not rest on the failed tests (ADR-0029, Alternatives; A-0006, Reason). Two checks still read the frontier, G-04 and G-08, both FLAG only. G-08 flags every claim pool because the validated region is empty, so a plan that names pools exits 10 at best, and the product text says so (ADR-0029, `docs/product-direction.md`). A-0006 Change 2 later makes both checks optional rules, left out of the shipped default sets. The failures cost the gate a capacity story, not its evidence checks.
- **Cancelled is not null.** T2, T5, T6(ii) and T7 are published as cancelled, neither pass nor fail (RESULTS lines 11 to 14). K2 and K9 did not fire, and their consequences apply by Jeff's decision, "not on evidence" (RESULTS lines 11 and 12). The published nulls are T1, T3(1) and T3(2) only (A-0006 Change 1). No claim about model-family correlation follows from the spine.
- **Several items ran over, and no burn check fired.** M7 took 30.2 h against 12 for a test that never ran scored. M1, A2 and M8 also ran over their estimates. M2 to M6 under-spending offset part of them, and the Musts still ended 4.3% over on the roadmap's sides, inside the 30% threshold (ADR-0033). K6′ reads as under budget only if M9's 10.0 h counts, and M9 will never be built, so ADR-0033 does not treat that margin as work that came in under.
- **Part of the last hours are not from logs.** 181 of the 2026-12-01 minutes come from Jeff's account and a handoff timeline, not from logs on this Mac. On the strictest reading, K6′ is 23.9% over if they are counted twice and 15.8% over if they are left out; neither fires (ADR-0033).
- **Declared fixes to a frozen test did not make it runnable.** A-0004 and A-0005 declared the T2 CLI differences: sampling settings, and thinking (ADR-0021, ADR-0028). The later probe still failed H1 as written. It also showed that `--effort low` had no shown effect on Haiku, so A-0005's own "Read as" failed closed. T2 was then cancelled (A-0006). M7, the spine's largest charged item at 1,815 minutes (ADR-0033), ended without a scored run.

## 7. What stays open

Both lines were raised for Jeff's decision in #242, which reads the roadmap's stages with A-0006. Neither is removed by A-0006.

- **Stage 4, the CLI checks.** H1 failed as written in the probe of 2026-11-12 (about 585 tokens added by the CLI), and both captures of 2026-11-15 stopped (`docs/t2/hosted-cli-design.md`, "Probe results" and "Decided after the probe, and the capture"; the two capture receipts in `data-manifests/t2/cli/`). Their only use was T2's scored run. The question for Jeff is whether they count as run, with H1's failure recorded. Until he decides, stage 4 has not exited (ADR-0033).
- **Stage 8, the cards line.** "At least 4 LAB and FIELD-OSS cards validate with intervals and expiry" is unmet. A-0006 Change 1 removes only T2's cards. No measured LAB or FIELD-OSS card exists: the cards in `tools/t6/registry/` are synthetic (`is_synthetic: true`), and none is in the Must plan (RM section 3.2, `docs/plan/p3-rm-sections.md`); every committed card, in `tools/t6/registry/` and `examples/`, is synthetic.

With this retrospective merged, the spine retrospective line of stage 8 holds. Stage 8's exit still depends on the cards line and, as an entry, on stage 4.

Update, 2026-12-02: ADR-0034 (#245, merged on Y A-109) decided both lines. The CLI checks count as run, with H1's failure recorded, and the cards line is cut. Stages 4 and 8 have exited.
