# Week-3 status (wk03, Sun 2026-11-01 to Sat 2026-11-07)

As of `76b7ae9` (2026-12-02 UTC). This is the weekly roll-up that A-37 (#66) asks for. Fable checks all of week 3's hour rows in this PR, one by one, because they are dated before 2026-11-17 (CONTRIBUTING, Weekly roll-up).

This roll-up is late: it was due by Tuesday 2026-11-10 and is written on 2026-12-02.

## Merges against the approval log (ADR-0011, Process)

`git log --first-parent` on main for merges whose GitHub merge time is in week 3 (UTC), newest first: 56 merges, #83 (11-01 03:35) to #114 (11-07 17:20). Nothing merged on 11-04 or 11-05. The seven merges of the evening of 10-31 (#51 to #67, 21:47 to 21:51 UTC on 10-31) are week 2's, in `status-wk02.md`; the stack that merged from 03:35 UTC on 11-01 is week 3's, as `status-wk02.md` says. "D4" is "delegated merge per D4 (lead+Fable)" (CONTRIBUTING, Roles and merges). Fable's review rows are unattended, so no charged minutes move; "no Fable row" means the sign-off the message names has no `fable` hour row.

| Commit | PR | Merged (UTC) | Approval in the message | Hour rows |
|---|---|---|---|---|
| `8daed0e` | #114 | 11-07 17:20 | Jeff's Y A-49, not a delegated merge; Fable sign-off b86497d | `H-20261107-opus-03`; `H-20261107-jeff-02` (Y A-49); no Fable row |
| `4371d95` | #113 | 11-06 23:12 | delegated merge per D4 (lead+Fable); Fable sign-off 5ec9b32 | `H-20261106-opus-17`; `H-20261106-jeff-09` ("merge the grid receipt PR when Fable signs off"); no Fable row |
| `a33834c` | #112 | 11-06 20:44 | Jeff's Y A-48, not a delegated merge; Fable sign-off 211b789 | `H-20261106-opus-13`; `H-20261106-jeff-11` (Y A-48); no Fable row |
| `71e24cb` | #110 | 11-06 17:44 | Jeff's HIGH-STAKES Y A-47, not a delegated merge; Fable refute-first sign-off f3048a1 | `H-20261106-opus-07`; `H-20261106-jeff-07` (Y A-47), `H-20261106-jeff-03`; no Fable row |
| `929ee37` | #111 | 11-06 17:10 | delegated merge per D4 (lead+Fable); Fable sign-off 9aa6ea1 | `H-20261106-opus-06`; `H-20261106-jeff-06` ("merge 111 when Fable signs off"); no Fable row |
| `c748978` | #109 | 11-06 16:48 | Jeff's word "merge it" (2026-11-06 16:48 UTC, relayed), not a D4 merge: .github/ change; ci-ok green on a9d05f1 | `H-20261106-engineer-43` (merge; count once with opus-05); `H-20261106-jeff-44` ("merge it"), `H-20261106-jeff-41`, `H-20261106-jeff-42`, `H-20261106-engineer-41`; no Fable row |
| `2cbb17f` | #94 | 11-06 16:24 | delegated merge per D4 (lead+Fable); Fable sign-off f207727; "Jeff asked to merge on Fable's sign-off (2026-11-06)" | `H-20261106-opus-03`; `H-20261106-jeff-02` ("merge 94 when Fable signs off"); no Fable row |
| `8b5a9c4` | #108 | 11-06 15:28 | Jeff's Y A-46, not a delegated merge; Fable sign-off fc7278b | `H-20261106-opus-09` (merge); `H-20261106-jeff-08` (Y A-46); no Fable row |
| `8780905` | #107 | 11-03 21:49 | delegated merge per D4 (lead+Fable); Fable sign-off f251b07 | `H-20261103-opus-28`; `H-20261103-jeff-13` ("merge 107 when Fable signs off"); no Fable row |
| `afb6a4b` | #106 | 11-03 18:35 | delegated merge per D4 (lead+Fable); Fable sign-off d4d782d | none names the merge (`H-20261103-opus-26` ends 18:31, next bot row 21:28); `H-20261103-jeff-10` (Y A-45), `H-20261103-jeff-11` ("merge the receipt PR"); no Fable row |
| `55d678d` | #105 | 11-03 18:07 | delegated merge per D4 (lead+Fable); Fable sign-off df6a1d9 | `H-20261103-opus-24`; `H-20261103-jeff-09` ("merge 105 when Fable signs off", a late row); no Fable row |
| `9aeb837` | #104 | 11-03 17:48 | delegated merge per D4 (lead+Fable); Fable sign-off 0608508 | `H-20261103-opus-22`; `H-20261103-jeff-07` (Y A-44, cited); no Fable row |
| `79e760f` | #103 | 11-03 17:02 | delegated merge per D4 (lead+Fable); Fable round 2 sign-off 3fa29b2; cites Jeff "merge 103 when Fable signs off" | `H-20261103-opus-20`; `H-20261103-jeff-07` (Y A-44, cited); no row quotes "merge 103"; no Fable row |
| `116d75d` | #102 | 11-03 16:36 | delegated merge per D4 (lead+Fable); Fable sign-off 1fdddea | `H-20261103-opus-18` (starts 16:37; see Unmatched, timing); `H-20261103-jeff-05` ("defaults"), `H-20261103-jeff-07` (Y A-44); no Fable row |
| `808013e` | #101 | 11-03 03:01 | delegated merge per D4 (lead+Fable); Fable round 2 sign-off d13bd69; cites Jeff "merge 101 when Fable signs off" | `H-20261103-opus-12`; `H-20261103-jeff-06` (the ruling the message cites); no row quotes "merge 101"; no Fable row |
| `08b3430` | #100 | 11-03 02:50 | delegated merge per D4 (lead+Fable); Fable sign-off 666ef81 | `H-20261103-opus-09`; `H-20261103-jeff-03`, `H-20261103-jeff-04` (Y A-42, Y A-43); no Fable row |
| `66f85d9` | #99 | 11-03 00:29 | delegated merge per D4 (lead+Fable); Fable sign-off f0b6457 | `H-20261103-opus-04`; `H-20261103-jeff-01` ("Defaults" 00:23); no Fable row |
| `86e0eb5` | #98 | 11-03 00:12 | delegated merge per D4 (lead+Fable); Fable sign-off ad1774f; cites Jeff "merge 97 and build 5b when Fable signs off" (2026-11-02) | `H-20261103-opus-02`; no row quotes "merge 97 and build 5b"; no Fable row |
| `2818307` | #97 | 11-02 23:56 | delegated merge per D4 (lead+Fable); Fable sign-off 53e9f61 | `H-20261102-opus-07`; `H-20261102-jeff-03`, `H-20261102-jeff-04` (the two "defaults"); no Fable row |
| `2a8b14f` | #96 | 11-02 23:03 | delegated merge per D4 (lead+Fable); Fable sign-off 5e7267d | none names the merge; `H-20261102-opus-02` (ends 23:02) and `H-20261102-jeff-02` (the pins request); no Fable row |
| `a71d2bb` | #95 | 11-02 22:51 | delegated merge per D4 (lead+Fable); Fable sign-off fffacbf; cites Jeff's "no" to two sizes ("2026-11-02") | `H-20261102-opus-02`; `H-20261101-jeff-04` ("1. go smoke 2. no"); no Fable row |
| `3bd0a60` | #91 | 11-01 05:42 | delegated merge per D4 (lead+Fable); Fable sign-off 69a732b; "merge asked by Jeff, 2026-11-01" | `H-20261101-jeff-05` (Jeff: "merge #91 then pause"); no bot-lead row names the merge; no Fable row |
| `aa73700` | #90 | 11-01 05:27 | delegated merge per D4 (lead); light review (A-37), hour rows only; lead sign-off, green ci-ok on 4adc19e | `H-20261101-opus-18` (the message's match), `H-20261101-opus-19` |
| `e99e445` | #89 | 11-01 05:25 | delegated merge per D4 (lead+Fable); Fable sign-off 597ef29 | `H-20261101-opus-19` (names "#89 #90 merged"); Fable `H-20261101-fable-11` |
| `e31b88b` | #88 | 11-01 05:22 | delegated merge per D4 (lead+Fable); Fable sign-off 667d25b | `H-20261101-opus-16`; Fable `H-20261101-fable-11` |
| `28c3b66` | #87 | 11-01 05:14 | delegated merge per D4 (lead+Fable); Fable sign-off f039af5 | `H-20261101-opus-14`; Fable `H-20261101-fable-10` |
| `8ff9737` | #86 | 11-01 05:07 | delegated merge per D4 (lead+Fable); Fable sign-off fac6afe | `H-20261101-opus-12`; Fable `H-20261101-fable-08`, `H-20261101-fable-09` |
| `8a5e66d` | #85 | 11-01 04:57 | delegated merge per D4 (lead+Fable); Fable sign-off 100e31e | `H-20261101-opus-11` (budget row, hour rows), `H-20261101-opus-12` (window holds the merge); no Fable row |
| `b9dd414` | #62 | 11-01 04:46 | delegated merge per D4 (lead+Fable); Fable sign-off ceb6115 | `H-20261101-opus-10`; Fable `H-20261101-fable-07` |
| `b888f29` | #60 | 11-01 04:41 | delegated merge per D4 (lead+Fable); Fable sign-off 3c8502f | `H-20261101-opus-10`; Fable `H-20261101-fable-05`, `H-20261101-fable-06` |
| `13839fb` | #61 | 11-01 04:35 | delegated merge per D4 (lead+Fable); Fable sign-off 3b2d884 | `H-20261101-opus-10` (same row); Fable `H-20261101-fable-05`; see Unmatched (timing) |
| `874d6c9` | #63 | 11-01 04:35 | delegated merge per D4 (lead+Fable); Fable sign-off 6d4caad | `H-20261101-opus-10` (names "merged #63 #61 #60"); Fable `H-20261101-fable-05`; see Unmatched (timing) |
| `11af7b4` | #59 | 11-01 04:26 | delegated merge per D4 (lead+Fable); Fable sign-off adcab8c | `H-20261101-opus-08`; Fable `H-20261031-fable-01`, `H-20261031-fable-02` |
| `61c77ac` | #58 | 11-01 04:23 | delegated merge per D4 (lead+Fable); Fable sign-off 5226417 | `H-20261101-opus-08` (range); Fable `H-20261030-fable-02`, `H-20261030-fable-03` |
| `b25b9df` | #57 | 11-01 04:21 | delegated merge per D4 (lead+Fable); Fable sign-off 09edf02 | `H-20261101-opus-08` (range); Fable `H-20261029-fable-08`, `H-20261030-fable-01` |
| `d9c4c3a` | #56 | 11-01 04:18 | delegated merge per D4 (lead+Fable); Fable sign-off 92bfa5b | `H-20261101-opus-08` (range); Fable `H-20261029-fable-07` |
| `36562c7` | #55 | 11-01 04:16 | delegated merge per D4 (lead+Fable); Fable sign-off 279a311 | `H-20261101-opus-08` (range); Fable `H-20261029-fable-06` |
| `571b897` | #54 | 11-01 04:13 | delegated merge per D4 (lead+Fable); Fable sign-off 59b9eb4 | `H-20261101-opus-08` (range); Fable `H-20261029-fable-02`, `H-20261029-fable-04`, `H-20261029-fable-05` |
| `4bdb078` | #53 | 11-01 04:10 | delegated merge per D4 (lead+Fable); Fable sign-off 02f4be3 | `H-20261101-opus-08` (names "#52-#59 restacked and merged"); Fable `H-20261029-fable-03` |
| `2248d1d` | #52 | 11-01 04:07 | delegated merge per D4 (lead+Fable); Fable sign-off fe8e3a4 | `H-20261101-opus-08`; Fable `H-20261029-fable-01` |
| `5e5b663` | #84 | 11-01 04:04 | light review per A-37, week-2 hour rows only; lead sign-off on 69d8104, green ci-ok; the message has no D4 wording | `H-20261101-opus-07` (hours PR #84); rows are week 2's, checked in #88 |
| `8b4e647` | #82 | 11-01 04:01 | delegated merge per D4 (lead+Fable); Fable sign-off 5a9d79f | `H-20261101-opus-07`; Fable `H-20261101-fable-03`, `H-20261101-fable-04` |
| `df6466b` | #81 | 11-01 03:59 | delegated merge per D4 (lead+Fable); Fable sign-off 29871c0 | `H-20261101-opus-07` (range); Fable `H-20261031-fable-11`, `H-20261101-fable-01`, `H-20261101-fable-02` |
| `990fc14` | #80 | 11-01 03:57 | delegated merge per D4 (lead+Fable); Fable sign-off 97faa06 | `H-20261101-opus-07` (range); Fable `H-20261031-fable-10`, `H-20261101-fable-01`, `H-20261101-fable-02` |
| `cecdd26` | #79 | 11-01 03:55 | delegated merge per D4 (lead+Fable); Fable sign-off 1069b1f | `H-20261101-opus-07` (range); Fable `H-20261031-fable-10`, `H-20261031-fable-11`, `H-20261101-fable-01`, `H-20261101-fable-02` |
| `a8a6e7c` | #78 | 11-01 03:54 | delegated merge per D4 (lead+Fable); Fable sign-off 16ff16e | `H-20261101-opus-07` (range); Fable `H-20261031-fable-09` |
| `7edc72d` | #77 | 11-01 03:52 | delegated merge per D4 (lead+Fable); Fable sign-off 1497dc9 | `H-20261101-opus-07` (range); Fable `H-20261031-fable-08`, `H-20261031-fable-09` |
| `3829648` | #76 | 11-01 03:50 | delegated merge per D4 (lead+Fable); Fable sign-off 5d9101b | `H-20261101-opus-07` (names "#72-#82 in order"); no Fable row |
| `81644b5` | #75 | 11-01 03:49 | delegated merge per D4 (lead+Fable); Fable sign-off 34ed2ae | `H-20261101-opus-07` (names "#72-#82 in order"); no Fable row |
| `ea7509b` | #74 | 11-01 03:47 | delegated merge per D4 (lead+Fable); Fable sign-off 679f5e0 | `H-20261101-opus-07` (names "#72-#82 in order"); no Fable row |
| `f21ee0f` | #73 | 11-01 03:46 | delegated merge per D4 (lead+Fable); Fable sign-off 7754eae | `H-20261101-opus-06`, `H-20261101-opus-07` (the pair names the stack #72-#82 merged); no Fable row |
| `e47cc7a` | #72 | 11-01 03:44 | delegated merge per D4 (lead+Fable); Fable sign-off 674c7f0 | `H-20261101-opus-06`, `H-20261101-opus-07` (the pair names the stack #72-#82 merged); no Fable row |
| `912a3e6` | #70 | 11-01 03:39 | delegated merge per D4 (lead+Fable); Fable sign-off 821936d | `H-20261101-opus-06`; no Fable row |
| `50ee626` | #71 | 11-01 03:38 | delegated merge per D4 (lead+Fable); Fable sign-off cd7efa3 | `H-20261101-opus-06`; no Fable row |
| `d3b862e` | #69 | 11-01 03:36 | delegated merge per D4 (lead+Fable); Fable sign-off 794798e | `H-20261101-opus-06`, `H-20261101-opus-02` (CI re-run); no Fable row |
| `c52030e` | #83 | 11-01 03:35 | Jeff's Y A-41 on head 3b339ac (accepts scan red; test_d08 red from #48, fixed by #69); not a D4 merge | `H-20261101-opus-06` (merge); `H-20261101-jeff-01` (Y A-41); `H-20261101-opus-05` (key rotation) |

Counts by approval: 5 merges on Jeff's own Y (#83 A-41, #108 A-46, #110 A-47, #112 A-48, #114 A-49), 1 on Jeff's relayed word (#109, "merge it"), 48 delegated merges per D4 (lead+Fable), 1 delegated merge per D4 (lead) under light review for hour rows (#90), and 1 hour-row light-review merge (#84). Every cited Y has a `jeff-approval` row: A-41, A-42, A-43, A-44, A-46, A-47, A-48 and A-49, and A-45 (cited by #105 and #106 as the doubling-cap decision, not as a merge approval). #109's message says its hour row rides the next PR; the row is `H-20261106-engineer-43` plus Jeff's `H-20261106-jeff-41`, `-42` and `-44`.

Unmatched:

- Row corrections from Fable's check in #234 ride the next day file's PR (CONTRIBUTING, Hours: Session rows): `H-20261101-opus-09`, `-10`, `-18`, `-19`, `H-20261102-engineer-41`, `H-20261102-opus-02`, `H-20261103-opus-18`, `H-20261103-opus-26`, and new rows for the merges of #91 and #106. The totals in this file are the rows on main before those corrections. With them (#241), week 3 is 494 charged minutes in 134 rows, not 491 in 132: 11-01 181, 11-02 60, 11-03 138; M1 104, M5 56, M6 69, M7 155; the Must line through week 3 is 1941, 3 more than the report below.
- No bot-lead row names or holds the merge instant of #91 (05:42:46; the last bot row, `H-20261101-opus-19`, ends 05:34), #96 (23:03:07; `H-20261102-opus-02` ends 23:02), #102 (16:36:50; `H-20261103-opus-16` ends 16:35 and `H-20261103-opus-18`, which names it, starts 16:37) or #106 (18:35:26; `H-20261103-opus-26` ends 18:31 and the next bot row starts 21:28). Their work rows and Jeff's rows are in the table.
- #61 and #63 merged at 04:35:46 and 04:35:29, inside `H-20261101-opus-09` (04:32-04:37, about #60's blocker); the row that names them, `H-20261101-opus-10`, starts at 04:38. #85 merged at 04:57:46 inside `H-20261101-opus-12`, which names #86; #85's own work is `H-20261101-opus-11`. #89 merged at 05:25:27 inside `H-20261101-opus-18`; the row that names it, `H-20261101-opus-19`, starts 05:26.
- Fable sign-off rows exist for #52 to #63 and #77 to #82 (rows dated 10-29 to 11-01) and for #86 to #89 (11-01). None exists for #69 to #76, #85, #91 or #94 to #114 (no `fable` row is dated 11-02 to 11-07). Each of those messages except #109's names a Fable sign-off head sha, so the sign-off rests on the message, not on a row. #109 names no Fable review: it merged on Jeff's "merge it" with ci-ok on a9d05f1. For #70 to #76 the bot-lead rows `H-20261031-opus-25` to `-33` record Fable's findings on them.
- #95's message dates Jeff's "no" to two sizes 2026-11-02; the row that quotes the no is `H-20261101-jeff-04` ("1. go smoke 2. no", 11-01 05:37 UTC), and `H-20261102-opus-01` ends with "two sizes no". #98, #101 and #103 cite Jeff asking for the merge ("merge 97 and build 5b", "merge 101", "merge 103"); no `jeff-approval` row quotes those words. These are D4 merges, which need Fable's sign-off and the bot-lead row, not a Y, so no approval is unmatched.
- Possible double count on 11-02: `H-20261102-engineer-41` (22:21-22:30, 9 minutes) and `H-20261102-opus-01` (22:28-22:49, 21 minutes) overlap 22:28 to 22:30, and neither note says count once. Charged is 30 minutes for a 28-minute span. Correction: `engineer-41`, whose window is an "about" time, ends at 22:28 (7 minutes), its note naming `H-20261102-opus-01`. `H-20261102-opus-01` is left as it is: once `engineer-41` ends at 22:28 no minute is shared, so count once needs no note on it. It rides the next day file's PR (CONTRIBUTING, Hours: Session rows).
- #84 carries week 2's rows (dated 10-31); Fable checked them in #88 (the message says "hours: clean, 406 rows"). #90 carries `H-20261101-opus-18` and is the week-3 light-review hour-row PR.
- 21 merges on 11-01 (#52 to #59 and #70 to #82) merged a head that merges main into the signed sha, made after the sign-off. Each message says the diff is identical to the signed one. D4 says a push after a sign-off voids it, so these rest on that stated identity, not on a sign-off of the merged head.
- Y A-45 (`H-20261103-jeff-10`) approves a decision, not a week-3 merge; #105 and #106 cite it.

## PRs Fable reviews in this roll-up

Light review under (a) tests or (b) wording (CONTRIBUTING, Light review for tests and wording): none. That bullet merged with #145 (Y A-63) on 2026-11-11 19:44 UTC, after week 3 ended, so no week-3 merge message is the (a) or (b) one.

Product lane (merge message says "product lane"): none. The product lane first appears in #177 (merged 2026-11-19 15:54 UTC); no week-3 merge message uses the words.

The light-review hour-row PRs (#84, #90) are under A-37, not (a) or (b); Fable's check of week 3's hour rows covers #90's rows. #84's rows are week 2's (see Unmatched).

## Hours (`hours_lint.py --report --week 3`, rows on main as of `76b7ae9`)

```text
week 3 (2026-11-01 to 2026-11-07)
item approval attended charged unattended budget delta
M1 30 73 103 10 0 +103
M5 4 51 55 0 0 +55
M6 9 58 67 0 0 +67
M7 23 133 156 18 0 +156
M8 8 102 110 38 0 +110
Must through week 3: charged 1938 of 720 (+169.2%)
K6 (end of week 4): not due
K6a (end of week 6): not due
K6' (end of week 9): not due
```

The week-numbered FIRES and not-due lines are not the burn checks' triggers, which are A-0002's events (ADR-0014). K6 ran at ADR-0027 (#146, week 4) and did not fire.

Week 3's budget is a zero-minute bucket (`budget.csv`: `3,2026-11-01,2026-11-07,M1,0`), so each item's delta equals its charged minutes. All 132 rows are in the 29 per-PR files under `docs/killlog/hours/wk03/` (the daily hour file rule, Y A-62, began after 2026-11-11), and `hours_lint.py` with no arguments exits 0 on main.

## Day totals for Fable's check

Charged minutes per who, and the day's first and last charged window (from the rows' notes, UTC), against that day's merge times from the table. Fable's unattended minutes are not charged. The window notes marked "about" are Jeff's or the engineer's own estimates.

| Day | Source | Rows | Charged opus | Charged engineer | Charged jeff | Charged total | Fable (unattended) | First charged window | Last charged window | Merges that day (UTC) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-01 | 9 PR files | 35 | 156 | 0 | 24 | 180 | 66 | 00:00 (`opus-01`) | 05:42 (`jeff-05`) | 35, 03:35 to 05:42 |
| 2026-11-02 | 5 PR files | 13 | 47 | 9 | 5 | 61 | 0 | 22:21 (`jeff-41`) | 23:59 (`opus-07`) | 3, 22:51 to 23:56 |
| 2026-11-03 | 12 PR files | 42 | 117 | 5 | 13 | 135 | 0 | 00:00 (`opus-01`) | 21:50 (`opus-28`) | 10, 00:12 to 21:49 |
| 2026-11-05 | 1 PR files | 1 | 0 | 12 | 0 | 12 | 0 | 12:58 (`engineer-41`) | 13:10 (`engineer-41`) | 0 |
| 2026-11-06 | 7 PR files | 36 | 48 | 18 | 30 | 96 | 0 | 06:17 (`jeff-01`) | 23:13 (`opus-17`) | 7, 15:28 to 23:12 |
| 2026-11-07 | 2 PR files | 5 | 5 | 0 | 2 | 7 | 0 | 06:09 (`jeff-01`) | 17:21 (`opus-03`) | 1, 17:20 to 17:20 |

The six days total 491 charged minutes, which matches the report (M1 103, M5 55, M6 67, M7 156, M8 110). There are no rows or merges dated 11-04, and 11-05 has one engineer row (`H-20261105-engineer-41`, 12:58-13:10). The 11-01 rows start at 00:00 because the 10-31 session crossed midnight and its rows are split there. On 11-06 the count-once splits (`engineer-41`, `-42`, `-43` against `opus-04` and `opus-05`) sum to their shared windows, so their minutes differ from their windows' lengths by design. Merges outside every bot window on a day: #91 on 11-01, #96 on 11-02, and #102 and #106 on 11-03 (see Unmatched).

## Week 3 in brief

- **Gate build:** steps 1 to 4c, 5a and 2b merged as a stack (#70 and #72 to #82; #71 is the T1 draw) at 03:39 to 04:01 UTC on 11-01, after #83 (Y A-41, the blocked-terms key rotation) and the fix for `test_d08`, red on main since #48 (#69). Step 5b followed (#97, #98, #99) and step 6a (#111).
- **T2 build:** the generator, mutant templates, runner, sandbox, prompt, development set, local-model harness and stage-4 smoke runner merged on 11-01 (#52 to #63, #87). The formal smoke run passed K10 on 11-02 (#96).
- **Plan and scope:** the week-3 budget bucket (#85), the week-2 roll-up (#88), the seal rule narrowed for stage 5 (#100, Y A-42 and A-43), the P3 and RM plan sections (#101) and the M5 frontier design (#102, Y A-44). Jeff's gate defaults of 11-01 (#86) and the smoke and G-06 wording (#89).
- **T3:** the analytic frontier (#103), the Ciw oracle harness (#104), the T3(0) runner and its receipt, pass 66 of 66 (#105, #106), the T3(1) grid code (#107), the frontier frozen by hash in ADR-0020 (#108, Y A-46), then T3(1) fails, 118 of 192 (#113), recorded as K4 in ADR-0022 (#114, Y A-49).
- **T2 CLI sampling:** amendment A-0004 (#110, Y A-47; tag `prereg-v1-a4`) and its tag record in ADR-0021 (#112, Y A-48).
- **CI and settings:** one checks job on pull requests only and the CLAUDE.md local loop (#109), a virtualenv bump for GHSA-cx6f-vjhg-g3cc (#94) and the stage-4 pins (#95).
- **Hours:** the 10-31 and 11-01 hour rows (#84, #85, #90, #91).

## Open into week 4

- Week 4 opened with #116 (RESULTS.md with the T3(0) and T3(1) lines, and the week-4 budget row) on 11-08, after the last week-3 row (`H-20261107-opus-03`, 17:20-17:21 UTC on 11-07, "next steps put to Jeff").
- ADR-0022 left T3(2) and T5 to proceed as pre-registered on the frozen frontier, with K4 declared beside them; T3(2) ran in week 4 (#118 to #121).
- The T2 stage-4 CLI checks were still open; ADR-0027 says so at 11-11. #95 left recording the host CPU and binary hash to Jeff, which #96 recorded.
- Fable's minors carried by merged week-3 PRs: #107's four minors to the step-3 and 4 PR, #111's two minors to step 6b, #112's two minors (Jeff's hands-on tag row, the verify clause in ADR-0021) to the next PR.
- Open pull requests at the week's end: #92 (a dependabot bump of `astral-sh/setup-uv`, opened 11-01) and #93 (a dependabot python-group bump, closed unmerged on 11-08).
- This roll-up and week 4's were not opened by their Tuesdays; `docs/killlog/` has no `status-wk03.md` or `status-wk04.md` before them.
