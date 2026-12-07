# ADR-0024: T3(2) fails, and the transient is outside the plan

- Status: Accepted (merged on Jeff's Y A-51)
- Date (UTC): 2026-11-08 · Deciders: Jeff (approver, via the carrying PR's merge Y A-51; not a prereg amendment, so no tag) · Proposer: build lead (Opus)
- Item / step: M6 · W1-40 · Sources: prereg T3 (Threshold, "T3(2) shocks", Kill rule line 138, Reporting), ADR-0020, ADR-0022, ADR-0023, `docs/roadmap.md` stage 7

## Context

T3(2)'s scoring pools ran once from clean `main` `42320cf` (the merge of ADR-0023, which quotes the buffer's hash; tag `prereg-v1-a4`; frontier hash `7e0129d9…dfbe16`, ADR-0020) on 2026-11-08, 18:11:27–18:12:21 UTC, seeds 200–229: `uv run python tools/t3/shock.py score`. No scoring pool or other shock had been simulated before (ADR-0023). Receipt `data-manifests/t3/t32/scoring-20261108T181221Z.json` (SHA-256 `7ed78f2e…c81892d7`, pointer `receipts/t3-t32-scoring-20261108t181221z.json`). 6 of the 12 scoring pools are covered; a pass needs 11 (T3 Threshold). T3(2) fails.

## Decision

T3's consequence applies as frozen (line 138): "the transient is declared outside the plan, and the artifact says so." Therefore:

- The project makes no claim about head-count needed through a step-change shock. The buffer of ADR-0023 is used nowhere: not by the gate, whose G-04 and G-08 read only the frozen steady-state frontier, and not by the worked example (stage 11).
- The artifact says so in three places, each built in its own stage: the README and WRITEUP state that sizing through a shock is outside the plan, citing this ADR (stage 14); the worked example sizes steady state only and says the same beside its sizing table (stage 11); the gate's design doc names it under G-04 in the next docs PR that touches it.

## Consequences

- Unchanged: the frontier stays frozen (ADR-0020), K4 stands (ADR-0022), and T3(2)'s failure is not a K rule, so no stage stops. For roadmap stage 7, T3(2) is logged; the shock buffer its "done when" names is void under line 138, and the next docs PR touching `docs/roadmap.md` says so, citing this ADR. K6 runs when T1 is logged too.
- What the receipt shows, for the record only: 3 pools are under-sized, the large pools at small steps, (−0.15, 13), (−0.15, 34) and (−0.25, 34), where the negative intercept (a ≈ −0.13) leaves F_pre + buffer below a small observed P90 (below zero at (−0.15, 34)); 3 are over-sized, the −0.35 step at c = 2, 5 and 13, where post-step utilization is about 0.98, beyond the calibration's largest (0.90), and the frontier's post-step steady state (62.6 at c = 2) is far above what 500 units after the step reach (13.2); no −0.35 pool reached its level in the window. The covered six are (−0.15, 2), (−0.15, 5), (−0.25, 2), (−0.25, 5), (−0.25, 13) and (−0.35, 34). Every replication cleared its window within the first horizon.
- T3(2)'s `RESULTS.md` line is added in the same PR as this ADR.
- Revisit only through an amendment (COMMON §6) that tests a changed buffer form on new shocks, reported as secondary; never by refitting or re-scoring these pools.

## Alternatives considered

None under the frozen rule: the consequence is pre-registered and the coverage rule leaves no choice at 6 of 12.

## Hours estimate 15 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
