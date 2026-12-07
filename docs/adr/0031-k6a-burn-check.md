# ADR-0031: The K6a burn check does not fire

- Status: Accepted when the carrying PR merges on Jeff's own Y
- Date (UTC): 2026-11-19 · Deciders: Jeff (approver, via the carrying PR's merge Y) · Proposer: build lead (Opus)
- Item / step: A2 · W1-40 · Sources: `prereg/COMMON.md` §7 (K6a), A-0002 and A-0006 Change 6 (when it runs), ADR-0006 (budget and hour accounting), ADR-0014, ADR-0027 (K6), ADR-0030, `docs/roadmap.md` "Burn checks", `docs/plan/p3-rm-sections.md` (RM §3.2)

## Context

A-0006 Change 6 moved K6a to the push of `prereg-v1-a6`, with T2 counted as cancelled. Jeff pushed that tag at 2026-11-16 04:21:20 UTC, on `3ffcfde` (ADR-0030). The rule is ADR-0006's, with the sides the roadmap gives it:
- **Budgeted side.** The budget of record's per-item Must estimates for the items of every stage that has exited, and of the check's own stage (8), plus A1 and A2.
- **Charged side.** The charged Must minutes logged to those same items.

Stages 1, 2, 3, 5, 6 and 7 have exited; stage 8 is the check's own. So the items are the spine, M1 to M7, plus A1 and A2; M7 counts from K6a (roadmap). Stage 9 (M8) has not exited.

## Decision

K6a **does not fire**.

- **Budgeted,** from RM §3.2: M1 6.0 h, M2 6.0, M3 10.0, M4 8.0, M5 7.0, M6 9.0, M7 12.0, A1 1.0, A2 1.0. Total 60.0 h (3,600 min). K6a fires only above 15% over, which is more than 4,140 min.
- **Charged,** every hour row with `charged = Y` on those items for work up to the tag push, including the 2026-11-16 rows in this PR's day file (rows in `docs/killlog/hours/`, hours-lint clean):

  | Item | M1 | M2 | M3 | M4 | M5 | M6 | M7 | A1 | A2 | Total |
  |---|---|---|---|---|---|---|---|---|---|---|
  | Minutes | 694 | 46 | 464 | 308 | 144 | 125 | 1,815 | 9 | 486 | 4,091 |

  4,091 min is 68.2 h, 13.6% over the budget.
- **The 2026-11-16 share.** Of those minutes, 82 are from 2026-11-16 before 04:21:20 UTC, all on A2: the lead's work on the 11-15 day file, A-0006 and #177, and Jeff's `Y A-90`, `Y A-91` and `Y A-92` and his two hands-on runs (the #177 script and the tag). A row that spans the tag push counts only up to it.
- **The margin holds under any split of that day.** If all 118 charged minutes the lead and Jeff logged on 2026-11-16 before the tag counted on the spine, including the 36 on M8, the total would be 4,127 min, 14.6% over. That is still not more than 15%.

## Consequences

- **M9 is not cut to the S preset by K6a.** Whether M9 is built at all is Jeff's decision before T6(i) runs (A-0006 Change 5, ADR-0030). T7 is not cancelled by K6a.
- **The T5(b) clause is moot,** because T5 is cancelled (A-0006 Change 6).
- **Excluded from both sides and shown here,** as the roadmap requires: M8 299 min up to the tag push (263 before 2026-11-16 and 36 on the quickstart, #187 and #188).
- **Item-level overruns that the total absorbs:** M7 (1,815 against 720), A2 (486 against 60) and M1 (694 against 360). M2, M3, M4, M5, M6 and A1 are under.
- **The next check is K6′,** when T4's first run is logged (stage 11): Musts more than 30% over (A-0002).
- `tools/hours_lint.py --report`'s week-numbered lines are not this check (ADR-0014).

## Alternatives considered

None. The trigger is fixed by A-0006. The items, the sides and the threshold are fixed by ADR-0006 and the roadmap.

## Hours estimate 15 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
