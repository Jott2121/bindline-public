# ADR-0033: The K6′ burn check does not fire; T1's A1 slot is not taken

- Status: Accepted when the carrying PR merges on Jeff's own Y
- Date (UTC): 2026-12-01 · Deciders: Jeff (approver, via the carrying PR's merge Y) · Proposer: build lead (Opus)
- Item / step: A2 · W1-40 · Sources: `prereg/COMMON.md` §7 (K6′), A-0002 ("Logged"; event triggers; T1 line 107), A-0006 Changes 1, 4 and 5, ADR-0006 (budget and hour accounting), ADR-0014, ADR-0027 (K6), ADR-0031 (K6a), ADR-0032, `docs/roadmap.md` "Burn checks", `docs/plan/p3-rm-sections.md` (RM §3.2 and §3.5), `prereg/T1-field-backtest.md` "Calibration (A1)"

## Context

A-0002 moved K6′ from the end of week 9 to "When T4's first run is logged", and A-0006 Change 4 keeps that trigger. A-0002 defines the instant: a run is logged when its outcome is in the kill-log, an ADR or an hour row merged to `main`, and a burn check worded "when X is logged" is computed as of the merge that logs X.
- #218 merged T4's first run (the gate quickstart, PASS, median 0.1668 s) into `RESULTS.md` at 2026-12-01 04:25:55 UTC, on Y A-102. It carried no ADR and no hour row.
- #224 merged at 2026-12-01 13:22:31 UTC (`b1dc258`). Its day file holds the first hour rows with T4's outcome (H-20261201-opus-04, H-20261201-opus-11). That merge logs T4's first run, so K6′ is computed as of it.

The rule is ADR-0006's: cumulative charged Must minutes against budgeted Must minutes, Should and Could excluded. It fires only above 30% over (roadmap, "Burn checks").

The sides are the roadmap's:
- **Budgeted side.** The budget of record's per-item Must estimates (RM §3.2) for the items of every stage that has exited when the event is logged, and of the check's own stage (11), plus A1 and A2. M10 and M12 count from K6′, and M7 from K6a.
- **Charged side.** The charged Must minutes logged to those same items. Minutes on other items are excluded from both sides and shown.

Which stages have exited at #224's merge:
- **Stages 1 to 3, 5 to 7 and 9 have exited.** Stage 9 (M8) is recorded complete by ADR-0032.
- **Stages 4 and 8 are not recorded as exited.** ADR-0027 left stage 4 open (its CLI checks). ADR-0031 ran at stage 8 as its own stage; stage 8 has no spine retrospective and no T2 cards, since T2 is cancelled (A-0006 Change 1). M7, which both carry, counts all the same: the roadmap counts M7 from K6a on.
- **Stage 10 has not exited.** Its "done when" lines need the M9 generator's S and M runs and its hashes. Jeff decided under A-0006 Change 5 that M9 is not built and that T6(ii) and T7 do not run (2026-11-19 15:22 UTC, "cancel both"), so those lines never hold. T6(i)'s outcome is in `RESULTS.md` (#216, PASS 40 of 40) and in the kill-log (#224's rows).
- **Stage 11 is the check's own stage.** Its item is M10. A-0006 Change 1 stops the worked example, so M10 is never built; T4 checks the gate quickstart instead (Change 4).

So the items are M1 to M8, M10 and M12, plus A1 and A2. M9 is out: stage 10, its only stage, has not exited and is not the check's stage. M11 (T5, cancelled) and M13 belong to later stages.

## Decision

K6′ **does not fire**.

- **Budgeted,** from RM §3.2: M1 6.0 h, M2 6.0, M3 10.0, M4 8.0, M5 7.0, M6 9.0, M7 12.0, M8 14.0, M10 6.0, M12 5.0, A1 1.0, A2 1.0. Total 85.0 h (5,100 min). K6′ fires only above 30% over, which is more than 6,630 min.
- **Charged,** every hour row with `charged = Y` on those items for work up to #224's merge, including rows committed after it (rows in `docs/killlog/hours/`, hours-lint clean). Every row on `main` at `b1dc258` is before the merge; the last ends at 13:10.

  | Item | M1 | M2 | M3 | M4 | M5 | M6 | M7 | M8 | M10 | M12 | A1 | A2 | Total |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | Minutes | 694 | 46 | 464 | 308 | 144 | 125 | 1,815 | 874 | 0 | 0 | 9 | 811 | 5,290 |

- **Minutes before the merge that have no row yet,** which ride the next day file as corrections: 31 at most, all one-minute rows except the first.
  - The lead's 13:10-13:22 on #224 (12, A2).
  - Jeff's hands-on acts on 2026-12-01, which Fable's review of #224 (m-2) found unlogged. On M8 (7): #212's checks re-run; #212 merged with CI started (one act); the T4 job started; #216 opened; #216 merged; #218 opened; #218 merged. On A2 (10): #215 opened; #215 updated; #217 pushed; #217 opened; #217 closed; the cloud environment change; #219's branch; #220 opened; #220 merged; the repository setting.
  - Jeff's two decision messages on the merge route (04:42 and 04:48 UTC), if they are logged as rows (2, A2).
- **With them, the charged side is 5,321 min (88.7 h), 4.3% over the budget.**

**The result holds on every reading of the sides.** Each row below changes only the budgeted side; the charged side is 5,321 min, except where M7 is taken out of both sides.

| Reading | Items | Budgeted | Charged | Over (+) or under (−) | Fires above |
|---|---|---|---|---|---|
| Stage 10 counted as exited (M9 in) | M1–M10, M12, A1, A2 | 5,700 min | 5,321 | −6.6% | 7,410 min |
| The roadmap's sides (this decision) | M1–M8, M10, M12, A1, A2 | 5,100 min | 5,321 | +4.3% | 6,630 min |
| M10 also out (the worked example is stopped) | M1–M8, M12, A1, A2 | 4,740 min | 5,321 | +12.3% | 6,162 min |
| Only the items with logged work | M1–M8, A1, A2 | 4,440 min | 5,321 | +19.8% | 5,772 min |
| Rejected: M7 out, since stages 4 and 8 have not exited | M1–M6, M8, M10, M12, A1, A2 | 4,380 min | 3,506 | −20.0% | 5,694 min |

The last reading is wrong: the roadmap counts M7 from K6a whatever its stages do. It is shown because it is the one reading on which the Musts would come in under, and it is closed here by name.

Computed as of #218's merge instead (04:25:55, where T4's RESULTS line merged), the charged side is 5,214 min from rows, 5,227 with Jeff's 13 hands-on acts before it: 2.5% over on the roadmap's sides and 17.7% on the strictest reading. The decision is the same.

**The 2026-12-01 share.** Of the 5,290 minutes in rows, 257 are from 2026-12-01: 91 on M8 (T6(i) run 1, its results PR #216, T4's receipt and #218) and 166 on A2 (the merge route, #215, #217 and #219 to #224), with Jeff's `Y A-98`, `Y A-99`, `Y A-101`, `Y A-102`, `Y A-103` and `Y A-104`. Of them, 122 come from Jeff's account of the first session (00:12-02:11) and 59 from the second session's handoff timeline (03:28-04:26); neither session's log is on this Mac. The other 76 come from the session logs on this Mac. If the 181 were counted twice, the strictest reading would be 5,502 min, 23.9% over; if left out, 5,140 min, 15.8% over. Neither fires.

**T1's A1 slot is not taken.** T1 line 107, as A-0002 amends it, takes A1's Could slot at K6′ "on hours alone", and RM §3.5 allows a Could "only if Musts come in under estimate". On the roadmap's sides the Musts are 4.3% over, and on every stricter reading more. They are under only if M9's 10.0 h of budget counts, and M9 will never be built (A-0006 Change 5), so that margin is not work that came in under its estimate. The hour figures are the tables above; no A1 number exists. T1's RESULTS line now says "A1: not computed (slot not taken)", with this ADR cited after it.

## Consequences

- **K6′'s consequence does not bind.** The worked example is not cut to S only by K6′ and M13 does not shrink by it. Both are already decided otherwise: A-0006 Change 1 stops the worked example, and T4 checks the gate quickstart (Change 4).
- **This is the last burn check.** COMMON §7 has none after K6′.
- **T1's RESULTS line** changes its A1 clause only, to "A1: not computed (slot not taken); ADR-0033". T1's outcome, numbers and receipt are unchanged. The roadmap's "Burn checks" row and stage 11 record this ADR.
- **Excluded from both sides and shown here,** as the roadmap requires: none. No minutes are logged to M9, M11 or M13, or to any Should or Could, and no row falls after #224's merge.
- **Item-level overruns that the total absorbs:** M7 (1,815 against 720), A2 (811 against 60), M1 (694 against 360) and M8 (874 against 840). M2, M3, M4, M5, M6 and A1 are under; M10 and M12 have no minutes logged. T6(i)'s work is logged to M8, not M12.
- `tools/hours_lint.py --report`'s week-numbered lines are not this check (ADR-0014).

## Alternatives considered

- **Compute K6′ as of #218's merge.** Rejected: A-0002 computes a burn check as of the merge that logs its event in the kill-log, and #218 carried no ADR or hour row. Shown above: it changes no outcome.
- **Count M9 on the budgeted side.** Rejected: stage 10 has not exited, and the roadmap counts M9 only from a check at which stage 10 has exited or is the check's stage. Shown in the table: it changes whether the Musts read as under, not whether K6′ fires.
- **Take the A1 slot.** Rejected: on hours alone, the Musts are over their estimate on the roadmap's sides.

## Hours estimate 20 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
