# Week-2 status (wk02, Sun 2026-10-25 to Sat 2026-10-31)

As of `28c3b66` (2026-11-01 UTC). This is the weekly roll-up that A-37 (#66, light review) asks for. Fable checks all of week 2's hour rows in this PR.

## Merges against the approval log (ADR-0011, Process)

`git log --first-parent` on main for merges dated in week 2, the approval each merge body cites, and the hour row for that approval.

| Commit | PR | Approval in the body | Hour row |
|---|---|---|---|
| `c58c3fd` | #67 | delegated merge per D4 (lead+Fable); Fable round 3 sign-off at 09aab22 | `H-20261031-opus-19` (merge), `H-20261031-fable-07` (sign-off) |
| `6239b8c` | #68 | Y A-40 | `H-20261031-jeff-09`, `H-20261031-jeff-11` |
| `3d454ed` | #48 | Y A-34 | `H-20261031-jeff-06` |
| `96fd8af` | #65 | Y A-39 | `H-20261031-jeff-07` |
| `db1a429` | #66 | Y A-37 | `H-20261031-jeff-04`, `-05`, `-10`, `-11` |
| `c3b3f36` | #64 | Y A-38 | `H-20261031-jeff-07` |
| `301f130` | #51 | Y A-36 | `H-20261030-jeff-02` |
| `281332e` | #50 | delegated merge per D4 (Elon+Fable); Jeff's Y T2-design | `H-20261027-jeff-01` (the Y), `H-20261027-elon-02` (merge, added by PR-65); no Fable sign-off row |

Every merge cites an approval that has a `jeff-approval` row, or is a D4 merge with Fable's sign-off on the merged head.

Unmatched: Fable's round-2 sign-off on #50 at `4beaa3a` has no Fable row (unattended, so no charged minutes move). #50's D4 merge row, `H-20261027-elon-02`, was added by PR-65 after this roll-up merged: Elon logged only the merge instant, so it takes the 1-minute window used by the earlier D4 merge rows (Jeff relaying Elon, 2026-11-01).

- The seven Oct 31 merges (`301f130` to `c58c3fd`) used local CI under CONTRIBUTING's local-CI rule, because GitHub Actions minutes ran out until Nov 1. Elon ran it; Jeff relayed the results (`H-20261031-jeff-12`).
- `3d454ed` (#48) broke `test_d08` on main. Local CI had reported 12/12 on that head. #69 fixed it on Nov 1 (week 3).
- Week-2 work that merged on Nov 1 (#52–#63, #69–#82) is in week 3's merge table.

## Hours (`hours_lint.py --report --week 2`, rows on main as of PR-65)

```text
week 2 (2026-10-25 to 2026-10-31)
item approval attended charged unattended budget delta
M1 36 64 100 12 0 +100
M3 25 29 54 6 0 +54
M7 1 157 158 117 0 +158
M8 2 104 106 44 0 +106
Must through week 2: charged 1447 of 720 (+101.0%)
K6 (end of week 4): not due
K6a (end of week 6): not due
K6' (end of week 9): not due
```

Week 2's budget is a zero-minute bucket (ADR-0014; CONTRIBUTING, Hours), so each item's delta equals its charged minutes. The burn checks K6, K6a and K6′ are not due.

## Hour-row corrections in this PR (Fable's week-2 check)

- `H-20261029-opus-15` and `H-20261029-opus-16` both charged 23:03–23:05 UTC. Count once: opus-15 is now 3 minutes (23:00–23:03), opus-16 stays 2, and each note names the other. M7 charged drops by 2.
- `H-20261027-elon-01` had an empty `pr`; it is now `PR-30`, its file.

## Week 2 in brief

- **T1:** prereg tag `prereg-v1-a3` was signed and pushed (A-35, ADR-0018). Part 1 (n = 146) and Part 2 (dev 43, holdout 103) ran on Jeff's Mac. ADR-0017 records the split (#48, #71).
- **T2:** the generator design merged (#50), and the build ran through the sandbox, prompt, development set, harness and smoke runner (#52–#63). These were reviewed in week 2 and merged on Nov 1.
- **Gate:** A-40 put the gate first (ADR-0019, #68). The design merged as #67, and gate steps 1–4 and 5a were built and reviewed (#70, #72–#82). They merged on Nov 1.
- **Process:** A-36 (#51: count once, the window-end rule, D4 to the lead) and A-37 (#66: light review for hour rows, and this weekly roll-up).

## Open into week 3

- The formal T2 stage-4 smoke run (K10) on merged code, with the line-50 CLI checks. This waits for Jeff.
- Gate step 5b (the frontier interface) waits for Jeff's go-ahead. It is near the sealed queueing work.
