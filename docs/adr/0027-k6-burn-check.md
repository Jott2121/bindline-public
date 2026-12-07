# ADR-0027: The K6 burn check does not fire

- Status: Accepted when the carrying PR merges on Jeff's own Y
- Date (UTC): 2026-11-11 · Deciders: Jeff (approver, via the carrying PR's merge Y) · Proposer: build lead (Opus)
- Item / step: A2 · W1-40 · Sources: `prereg/COMMON.md` §7 (K6), A-0002 (event triggers), ADR-0006 (budget and hour accounting), ADR-0014, `docs/roadmap.md` "Burn checks", `docs/plan/p3-rm-sections.md` (RM §3.2)

## Context

A-0002 moved K6 from the end of week 4 to "When T1 and T3(2) are both logged". T3(2) was logged by ADR-0024, and T1 by ADR-0026 (#143, merged 2026-11-11 16:20 UTC on Y A-61), so K6 falls due at that merge. The rule is ADR-0006's as the roadmap applies it: cumulative charged Must minutes against budgeted Must minutes for the items of every exited stage and of the check's own stage (7), plus A1 and A2. Stages 1, 2, 3, 5 and 6 have exited; stage 4 has not (its CLI checks are open), so M7 is not counted.

## Decision

K6 **does not fire**. Budgeted, from RM §3.2's per-item Must estimates: M1 6.0 h, M2 6.0, M3 10.0, M4 8.0, M5 7.0, M6 9.0, A1 1.0, A2 1.0, total 48.0 h (2,880 min). Charged, every hour row with `charged = Y` on those items for work up to the #143 merge, including rows committed after it (rows in `docs/killlog/hours/`, hours-lint clean): M1 694 min, M2 46, M3 464, M4 308, M5 144, M6 108, A1 9, A2 114, total 1,887 min (31.5 h). That is 34.5% under the budget, and K6 fires only at more than 20% over.

## Consequences

- No Should is dropped and the drop order is not applied. K6a is next, when T1 and T2 are both logged (stage 8); K6′ when T4's first run is logged (stage 11), which also decides T1's A1 slot (A-0002).
- Excluded from both sides and shown here, as the roadmap requires: M7 323 min and M8 263 min.
- Item-level overruns that the total absorbs: M1 (694 against 360) and A2 (114 against 60). M3 (464 against 600) and M2, M4, M5, M6 and A1 are under.
- `tools/hours_lint.py --report`'s week-numbered K6 lines are not this check (ADR-0014).

## Alternatives considered

None: the trigger, the items and the thresholds are fixed by A-0002, ADR-0006 and the roadmap.

## Hours estimate 15 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
