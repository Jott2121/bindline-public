# ADR-0026: K3: T1 fails, and the additive baseline becomes the default sizing

- Status: Accepted when the carrying PR merges on Jeff's own Y
- Date (UTC): 2026-11-11 · Deciders: Jeff (approver, via the carrying PR's merge Y; not a prereg amendment, so no tag) · Proposer: build lead (Opus)
- Item / step: M4 · W1-40 · Sources: prereg T1 (Threshold, Kill rule lines 119–121, Reporting) and COMMON §5, §7 (K3); ADR-0017, ADR-0025

## Context

T1 ran once on Jeff's Mac from clean `main` `54182e1` (tag `prereg-v1-a4`) on 2026-11-11 at 13:13:40 UTC, after the unsealing record (ADR-0025, #141, Y A-60). Two earlier attempts the same morning stopped at the export-key check, before anything under `sealed/` was opened, and wrote nothing. Receipt `data-manifests/t1/receipt/t1-receipt.json`, SHA-256 `cf187029…2bab9b8d` (pointer `receipts/t1-20261111t131340z.json`); its code hashes and record SHA-256 equal ADR-0025's. n = 146, dev 43, n_h = 103, not underpowered.

## Decision

T1 **fails** (T1 Threshold): on the holdout the frontier's ΔMAE is +0.332 merges [−0.051, +1.023] for y1 and +12.21 h [+1.16, +28.23] for y2, so neither metric is below 0 and the y2 interval is above 0. T1 fails, so K3's consequence applies now (T1 line 120; COMMON §7): "the additive baseline becomes the default sizing model, and the gate's queue-region check drops to FLAG only."

## Consequences

- Sizing defaults to the additive baseline (ŷ1 = p_h·H + p_a·A; ŷ2 the pre-window median). The frontier stays frozen (ADR-0020) and is reported, not used, for sizing.
- G-04 (`queue_region`) drops to FLAG: per `docs/gate/design.md` G-3 its severity is a rules-file parameter, so every rules folder the project ships (the worked example, the T6 rule sets) sets it to FLAG, citing this ADR; no gate code changes.
- K2 (with T2 failing) or K9 (with T5 failing) is read when T2 and T5 report; the K2/K3 decision is logged at stage 8 (COMMON §7). With T3(2) logged (ADR-0024), this merge makes the K6 burn check due (A-0002: "when T1 and T3(2) are both logged").
- The fail rests on few repositories: the two models' errors are equal in 100 of 103 on y1 and 95 of 103 on y2 (below capacity they are one prediction, ADR-0025); of the rest, 2 are worse and 1 better on y1, 6 worse and 2 better on y2.
- Report-only, from the same receipt: the frontier beats the reviewer-only null on y1 (−17.89 [−23.15, −13.33]), so "capacity proxy not excluded" does not apply; sensitivity (a) +0.345 [−0.051, +1.049] and +10.83 h [−0.02, +26.95]; (b) equals the primary view (Y A-55); ΔMAE_rel +0.009 [−0.006, +0.032] and +0.106 [+0.011, +0.259]; carry-over share 826 of 9,872 (8.4%) over 146 repositories.
- T1's `RESULTS.md` line is written from this receipt in this PR. Revisit only through an amendment tested as secondary (COMMON §6); never by re-scoring this run.

## Alternatives considered

None under the frozen rule: the pass rule is strict and K3's consequence is pre-registered.

## Hours estimate 20 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
