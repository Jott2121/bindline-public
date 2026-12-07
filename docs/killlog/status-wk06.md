# Week-6 status (wk06, Sun 2026-11-22 to Sat 2026-11-28)

As of `74f678a` (2026-12-01 UTC). This is the weekly roll-up that A-37 (#66) asks for. Fable checks all of week 6's hour rows in this PR.

The 11-22 day file arrived late. It rode #224 (merged 2026-12-01 13:22 UTC) as a correction, as the Session rows para allows (Fable #224 m-4).

## Merges against the approval log (ADR-0011, Process)

`git log --first-parent` on main has no merge whose GitHub merge time is in week 6 (UTC). The last week-5 merge is #213 (`27392b0`, 11-21 01:37 UTC), and the next merge is #212 (`0532241`, 12-01 00:32 UTC), in week 7. No approval is cited, so none is unmatched. No `jeff-approval` row is in week 6.

## PRs Fable reviews in this roll-up

None. No PR merged in week 6, so there is no light-review (a) or (b) PR and no product-lane PR.

## Hours (`hours_lint.py --report --week 6`, rows on main as of `74f678a`)

```text
week 6 (2026-11-22 to 2026-11-28)
item approval attended charged unattended budget delta
M1 0 0 0 0 0 +0
A2 0 8 8 0 0 +8
Must through week 6: charged 5033 of 720 (+599.0%)
K6 (end of week 4): not due
K6a (end of week 6): FIRES (+470.8% vs 15%)
K6' (end of week 9): not due
```

The week-numbered FIRES and not-due lines are not the burn checks' triggers, which are A-0002's events (ADR-0014). K6 ran at ADR-0027, K6a at ADR-0031 (did not fire), and K6′ at ADR-0033 (#225, did not fire; T1's A1 slot not taken).

## Day totals for Fable's check

| Day file | Rows | Charged opus | Charged jeff | Charged total | Fable (unattended) | First window | Last window | Merges that day (UTC) |
|---|---|---|---|---|---|---|---|---|
| `lead-20261122.csv` | 1 | 8 | 0 | 8 | 0 | 18:41 (`opus-01`) | 18:49 (`opus-01`) | none |

The one row (`H-20261122-opus-01`, A2) is 8 minutes, 18:41 to 18:49 UTC. It is the only week-6 row, so there are no 11-23 to 11-28 files.

## Week 6 in brief

- Nothing merged. #212 stayed open and the repository waited for the Actions minutes reset on 2026-12-01.
- The one session logged: the lead gave the GitHub billing steps, Jeff's card was refused, and Jeff chose to wait for the 12-01 reset; the lead set a reminder (`H-20261122-opus-01`; no Y that day).
- #214 (a dependency bump) was opened on 11-29, in week 7.

## Open into week 7

- #212 (T6(i) run 1's seed list and ADR-0032) was still open, waiting on the Actions reset and Y A-98.
- T6(i) run 1 and the T4 run wait for the reset (Y A-98, A-99 given in advance on 11-20).
- Actions minutes: the 11-22 card was refused; the next step is on 12-01.
