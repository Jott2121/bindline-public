# Week-4 status (wk04, Sun 2026-11-08 to Sat 2026-11-14)

As of `76b7ae9` (2026-12-02 UTC). This is the weekly roll-up that A-37 (#66) asks for. Fable checks all of week 4's hour rows in this PR, one by one, because they are dated before 2026-11-17 (CONTRIBUTING, Weekly roll-up).

This roll-up is late: it was due by Tuesday 2026-11-17 and is written on 2026-12-02.

## Merges against the approval log (ADR-0011, Process)

`git log --first-parent` on main for merges whose GitHub merge time is in week 4 (UTC), newest first: 59 merges, #116 (11-08 16:55) to #174 (11-14 01:26). Nothing merged on 11-09. "D4" is "delegated merge per D4 (lead+Fable)"; "local gate" is "merge per D4 local gate (Y A-52; lead+Fable+local loop)", Y A-52 being the standing approval (`H-20261108-jeff-07`) for the local gate that runs until 2026-12-01 (CONTRIBUTING, Roles and merges). Fable's review rows are unattended, so no charged minutes move; "no Fable row" means the sign-off the message names has no `fable` hour row. #142 has no GitHub merge time (see Unmatched); its time here is its commit's, 13:45:24 UTC.

| Commit | PR | Merged (UTC) | Approval in the message | Hour rows |
|---|---|---|---|---|
| `209c5a2` | #174 | 11-14 01:26 | "merged per D4"; Fable sign-off 11d93bd after two rounds; local loop green; no D4 local-gate wording | `H-20261114-opus-02`; `H-20261113-jeff-01`, `H-20261113-jeff-02`, `H-20261113-jeff-03`, `H-20261113-jeff-04` (the Ys it lists); no Fable row |
| `45823e5` | #173 | 11-14 00:52 | Jeff's Y A-88 (waives the line cap; Y A-80 caps the launches) | `H-20261114-opus-01`; `H-20261114-jeff-01` (Y A-88), `H-20261113-jeff-01` (Y A-80, cited); no Fable row |
| `e57b2fe` | #172 | 11-13 20:30 | "merged under D4 (calls nothing)"; Fable sign-off ba0f10e after four rounds; local loop green; no D4 local-gate wording | `H-20261113-opus-08`; no Fable row |
| `39089bf` | #171 | 11-13 19:04 | Jeff's Y A-87 (code that calls a hosted endpoint); Fable sign-off 8d50711; local loop green | `H-20261113-opus-07`; `H-20261113-jeff-04` (Y A-87); no Fable row |
| `fb23051` | #170 | 11-13 06:16 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 9291e13 | `H-20261113-opus-05`; no Fable row |
| `2419887` | #168 | 11-13 06:16 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 9d1ce53 (round 8); 477 lines under Jeff's Y A-86 | `H-20261113-opus-05` (window holds the merge); `H-20261113-jeff-03` (Y A-86); no Fable row |
| `efbcecd` | #169 | 11-13 03:56 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 8bab648 | `H-20261113-opus-04`; `H-20261113-jeff-01` (Y A-80, cited); no Fable row |
| `9be5388` | #167 | 11-13 02:05 | Jeff's Y A-85 (message says ~02:25 UTC); Fable sign-off 03093d7 (round 2); local loop green | `H-20261113-opus-03`; `H-20261113-jeff-02` (Y A-85, 01:56; the message says ~02:25); no Fable row |
| `24ea07d` | #166 | 11-13 01:36 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 5737ee8 | `H-20261113-opus-03`; no Fable row |
| `df32c62` | #165 | 11-13 01:21 | Jeff's Y A-79 (~01:20 UTC); Fable sign-off 07e1866; local loop green | `H-20261113-opus-03`; `H-20261113-jeff-01` (Y A-79 to A-82, one message); no Fable row |
| `f3a4a0e` | #164 | 11-13 01:12 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 3089250 | `H-20261113-opus-02`; no Fable row |
| `9683f30` | #163 | 11-12 23:21 | Jeff's Y A-78 (code that calls a hosted model); Fable signed d62cf16; local loop green | `H-20261112-opus-29`; `H-20261112-jeff-04` (Y A-78); no Fable row |
| `13f572f` | #162 | 11-12 21:47 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 5db1c55 | `H-20261112-opus-27`; no Fable row |
| `f85e2cf` | #161 | 11-12 19:25 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 19cde3f | `H-20261112-opus-26`; no Fable row |
| `afb814b` | #160 | 11-12 18:16 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off bf5187b | `H-20261112-opus-25`; `H-20261112-jeff-02` (Y A-75, A-77, cited); no Fable row |
| `788e2f1` | #159 | 11-12 17:31 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 93aeec2; the readings Y A-75 to A-77 are Jeff's, the merge is D4 | `H-20261112-opus-24`; `H-20261112-jeff-02` (Y A-75 to A-77, the readings); no Fable row |
| `d086738` | #158 | 11-12 07:35 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 5c15ad1 | `H-20261112-opus-21`; no Fable row |
| `863455e` | #157 | 11-12 06:42 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 6cdec56 | `H-20261112-opus-20`; no Fable row |
| `5233174` | #156 | 11-12 06:18 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off f494829 | `H-20261112-opus-19`; no Fable row |
| `4f24943` | #154 | 11-12 05:50 | Jeff's Y A-73 (code that calls a hosted model; 400-line cap waived); Fable signed a9f5d81; local loop green | `H-20261112-opus-16`; `H-20261112-jeff-01` (Y A-73), `H-20261111-jeff-07` (Y A-66, A-68, A-71); no Fable row |
| `6ae2b60` | #155 | 11-12 05:05 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off a2f26a8 | `H-20261112-opus-15`; no Fable row |
| `b22379e` | #153 | 11-12 05:05 | HIGH-STAKES Y A-72 (prereg amendment); Fable refute-first sign-off 8d34c43; local loop green | `H-20261112-opus-14`; `H-20261112-jeff-01` (Y A-72); no Fable row |
| `9bff229` | #152 | 11-12 00:10 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off da15c70 | `H-20261112-opus-02`; no Fable row |
| `0ba79a0` | #150 | 11-11 23:45 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off c46e677 | `H-20261111-opus-42`; no Fable row |
| `7c60d8a` | #151 | 11-11 23:23 | local gate, light review (a) (Y A-52, A-63; lead+local loop); no Fable sign-off, as light review | `H-20261111-opus-40`; no Fable row |
| `0190917` | #148 | 11-11 21:24 | Jeff's Y A-65; Fable signed 7402b23; local loop green | `H-20261111-opus-31`; `H-20261111-jeff-06` (Y A-65); no Fable row |
| `a9c3d75` | #149 | 11-11 21:21 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off c0d2722 | `H-20261111-opus-30`; no Fable row |
| `3c3c505` | #147 | 11-11 20:30 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 9208d36 | `H-20261111-opus-26`; no Fable row |
| `76f98e2` | #146 | 11-11 19:44 | Jeff's Y A-64; Fable signed 49b298b; local loop green | `H-20261111-opus-20`; `H-20261111-jeff-05` (Y A-64), `H-20261111-jeff-04` (the push); no Fable row |
| `6d45698` | #145 | 11-11 19:44 | Jeff's Y A-63; Fable signed f3125d6; local loop green | `H-20261111-opus-20`; `H-20261111-jeff-05` (Y A-63); no Fable row |
| `db3330d` | #144 | 11-11 19:43 | Jeff's Y A-62; Fable signed f21eace; local loop green | `H-20261111-opus-20`; `H-20261111-jeff-05` (Y A-62); no Fable row |
| `6bfa6fc` | #143 | 11-11 16:20 | Jeff's Y A-61; Fable signed 614b9e2; local loop green | `H-20261111-opus-11`; `H-20261111-jeff-03` (Y A-61); no Fable row |
| `37694ad` | #142 | 11-11 13:45 | local gate (Y A-52; lead+Fable+local loop); Fable signed f199236; never marked merged on GitHub, closed unmerged 2026-12-02 (see Unmatched) | `H-20261111-opus-04` (names the merge at f199236, window 13:32-13:46); no Fable row |
| `54182e1` | #141 | 11-10 23:28 | Jeff's Y A-60, not a delegated merge; Fable signed 096cb08; local loop green | `H-20261110-opus-44`; `H-20261110-jeff-08` (Y A-60); no Fable row |
| `aafa6c5` | #139 | 11-10 22:50 | Jeff's Y A-59 (a change to D4, not a delegated merge); Fable signed 30c4698; local loop green | `H-20261110-opus-39`; `H-20261110-jeff-07` (Y A-59), `H-20261110-jeff-05` (Y A-56); no Fable row |
| `b8a1f95` | #140 | 11-10 20:35 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off bb42b58 | `H-20261110-opus-34`; no Fable row |
| `f244bdc` | #138 | 11-10 20:02 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 9bc8f93 | `H-20261110-opus-30`; no Fable row |
| `c6a05d3` | #137 | 11-10 19:41 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off fa831f3 | `H-20261110-opus-27`; no Fable row |
| `cdc7fb7` | #136 | 11-10 19:08 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 93edf0b | `H-20261110-opus-23`; no Fable row |
| `aab0743` | #135 | 11-10 18:26 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 7db4924 | `H-20261110-opus-18`; no Fable row |
| `4472d20` | #133 | 11-10 17:45 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off cd81eda | `H-20261110-opus-15`; no Fable row |
| `a9f3f15` | #134 | 11-10 17:31 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 86e420d | `H-20261110-opus-12`; no Fable row |
| `2c7c274` | #131 | 11-10 17:31 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 758f736 | `H-20261110-opus-11`; no Fable row |
| `8fb41fe` | #132 | 11-10 16:58 | local gate (Y A-52; lead+Fable+local loop); Fable sign-off 248c077 | `H-20261110-opus-07`; no Fable row |
| `fd2d16c` | #130 | 11-10 15:43 | Jeff's Y A-53; Fable signed 0ce5178; local loop green | `H-20261110-opus-02`; `H-20261110-jeff-02` (Y A-53), `H-20261110-jeff-01` (hands-on); no Fable row |
| `96e254c` | #129 | 11-08 21:37 | Jeff's Y A-52; Fable signed 89aa3dd; local loop green | `H-20261108-jeff-07` (Y A-52), `H-20261108-jeff-06`; PR-99 rows `H-20261108-opus-20`, `H-20261108-opus-21`, `H-20261108-opus-22`; no row holds the merge instant 21:37; no Fable row |
| `ef5a612` | #128 | 11-08 21:22 | local gate (Y A-52; lead+Fable+local loop); no head sha in the message | `H-20261108-opus-21`; `H-20261108-jeff-07` (Y A-52); no Fable row |
| `f18f5e9` | #127 | 11-08 21:18 | local gate (Y A-52; lead+Fable+local loop); no head sha in the message | `H-20261108-opus-21`; `H-20261108-jeff-07` (Y A-52); no Fable row |
| `047b338` | #126 | 11-08 20:49 | merge per D4 under Jeff's (c) (lead+Fable+local loop; Actions down); ratified by Y A-52; no head sha in the message | `H-20261108-opus-20`; `H-20261108-jeff-06` (the relayed "(c)"), `H-20261108-jeff-07` (Y A-52 ratifies); no Fable row |
| `5dd6ae4` | #124 | 11-08 19:24 | delegated merge per D4 (lead+Fable); no head sha in the message | `H-20261108-opus-11`, `H-20261108-opus-13` (PR-94 file); no row holds the merge instant 19:24; no Fable row |
| `c1393ea` | #125 | 11-08 19:24 | delegated merge per D4 (lead+Fable); no head sha in the message | `H-20261108-opus-12` (PR-95 file); no row holds the merge instant 19:24; no Fable row |
| `7d6823c` | #123 | 11-08 19:07 | delegated merge per D4 (lead+Fable); no head sha in the message | `H-20261108-opus-12` (starts 19:08; see Unmatched, timing); no Fable row |
| `68bc0db` | #122 | 11-08 18:52 | delegated merge per D4 (lead+Fable); no head sha in the message | `H-20261108-opus-09` (PR-92; window ends 18:52); no Fable row |
| `2bf1108` | #121 | 11-08 18:32 | Jeff's Y A-51 (title; no D4 wording); Fable named in the message ("Fable on #121") | `H-20261108-jeff-04` (Y A-51, 18:32); no bot row names the merge (`H-20261108-opus-08` ends 18:28); no Fable row |
| `42320cf` | #120 | 11-08 18:11 | Jeff's Y A-50 (title; no D4 wording); Fable sign-off not stated in the message | `H-20261108-opus-08`; `H-20261108-jeff-03` (Y A-50, 18:10); no Fable row |
| `8acd01c` | #119 | 11-08 18:04 | delegated merge per D4 (lead+Fable); Fable sign-off 9a6cee8 | `H-20261108-opus-07`; no Fable row |
| `5c199b0` | #118 | 11-08 17:57 | delegated merge per D4 (lead+Fable); Fable sign-off 4c3ceaf | `H-20261108-opus-06`; no Fable row |
| `209b464` | #117 | 11-08 17:11 | delegated merge per D4 (lead+Fable); Fable sign-off 39ffc4f | `H-20261108-opus-04`; no Fable row |
| `da6e34f` | #116 | 11-08 16:55 | delegated merge per D4 (lead+Fable); Fable sign-off bedd01d | `H-20261108-opus-01` (RESULTS.md, week 4 opened), `H-20261108-opus-02` (window holds the merge); no Fable row |

Counts by approval: 18 merges on Jeff's own Y (#120 A-50, #121 A-51, #129 A-52, #130 A-53, #139 A-59, #141 A-60, #143 A-61, #144 A-62, #145 A-63, #146 A-64, #148 A-65, #153 A-72, #154 A-73, #163 A-78, #165 A-79, #167 A-85, #171 A-87, #173 A-88), 31 under the local gate (including #126 under Jeff's (c), #151 under light review (a) and #142), 8 delegated merges per D4 (#116 to #119 and #122 to #125, all before #126) and 2 whose messages say only "merged under D4" or "merged per D4" (#172, #174). Every cited Y has a `jeff-approval` row. So do the other Ys of the week, which settle questions and approve no merge of their own: A-54, A-55, A-57, A-58, A-66 to A-71, A-74 to A-77, A-81 and A-82 (A-56 is cited by #139, A-80 by #169 and #173, and A-86 by #168). #126 merged at 20:49 on Jeff's relayed "(c)" (`H-20261108-jeff-06`, 20:48), ratified by Y A-52 (`H-20261108-jeff-07`, 21:18), as CONTRIBUTING says.

Unmatched:

- Row corrections from Fable's check in #234 ride the next day file's PR (CONTRIBUTING, Hours: Session rows): `H-20261108-opus-02`, `-05`, `-12`, `-14`, `H-20261110-opus-08`, `-09`, `H-20261111-opus-06`, `-13`, `-14`, `-16`, `-17`, and new rows for the merges of #121 and #129. The totals in this file are the rows on main before those corrections. With them (#241), week 4 is 2021 charged minutes in 188 rows, not 2014 in 186: 11-08 160, 11-11 329; M1 25, M4 312, M5 90, M6 60, A2 154; the Must line through week 4 is 3962, and every cumulative figure from week 4 on is 10 more than the reports pasted before #241 (week 3's 3 and week 4's 7).
- #142 (`37694ad`, "T3 fit tests tolerate BLAS last digits; ADR-0025 Accepted in the index"): the commit is on main and `H-20261111-opus-04` records "merged at f199236", but GitHub shows PR #142 OPEN (head `f199236`, not an ancestor of main; `gh pr view 142`, 2026-12-02), so there is no GitHub merge time. Its time here is the commit's committer time, 13:45:24 UTC. The same commit adds `lead-20261111.csv`. Its committer is GitHub and its trailer names a cloud session, so it was written to main through GitHub, not made by merging the PR, and GitHub never marked #142 merged. The lead closed #142 on 2026-12-02 with a comment saying so.
- No bot-lead row holds the merge instant of #121 (18:32:50; `H-20261108-opus-08` ends 18:28 and the next row starts 18:33; Jeff's `H-20261108-jeff-04` records the Y A-51), #123 (19:07:36; `H-20261108-opus-11` ends 19:04 and `H-20261108-opus-12`, which names it, starts 19:08), #125 and #124 (19:24:38 and 19:24:41, in the gap between `H-20261108-opus-13`, ends 19:18, and `H-20261108-opus-14`, starts 19:25; their PR-94 and PR-95 work rows are in the table) or #129 (21:37:36; `H-20261108-opus-22` ends 21:35).
- No `fable` hour row is dated in week 4. Every merge that needed Fable cites a sign-off head sha in its message except #120 to #128: #120 names no Fable sign-off, #121 says only "Fable on #121", and #122 to #128 name no head sha. No row records any of those reviews (#116 to #174). Fable's minutes are unattended, so no charged minutes move; the week-5 roll-up has Fable rows from 11-15.
- #167: the message dates Jeff's Y A-85 "~02:25 UTC", but the merge was at 02:05:08 and `H-20261113-jeff-02` records the Y at 01:56 UTC. The row's time is before the merge; the message's is after it.
- #159's message dates the readings Y A-75 to A-77 at 17:31 UTC; `H-20261112-jeff-02` says 17:30.
- #172 and #174 say "merged under D4 (calls nothing)" and "merged per D4"; neither uses the local-gate wording that CONTRIBUTING's local-gate bullet prescribes for a merge in that period (both carry a Fable sign-off sha and "local loop green"). #120 and #121 cite Y A-50 and Y A-51 in their titles and have no D4 wording.
- Y A-83 and Y A-84 appear in no hour row, no doc and no commit message; the Ys run A-82 (`H-20261113-jeff-01`, one message "A-79 to A-82") then A-85. They may be unissued numbers; nothing in the repo confirms it.
- Day files: `lead-20261110.csv` was added by #130, `lead-20261111.csv` by #142 (see its bullet), `lead-20261112.csv` by #164, `lead-20261113.csv` by #174, and `lead-20261114.csv` by #180 (merged 2026-11-15 18:18 UTC, week 5). Week 3's `wk03/PR-86.csv` (11-07 rows) was added by #116 on 11-08, so those rows reached main in week 4.

## PRs Fable reviews in this roll-up

Light review under (a) tests or (b) wording (CONTRIBUTING, Light review for tests and wording): the bullet took effect when #145 merged on 2026-11-11 19:44 UTC (Y A-63), so only a PR merged after that can be an (a) or (b) PR. One week-4 merge message is the light-review one for a tests-only PR:

| PR | Title | Merge commit | Merge message |
|---|---|---|---|
| #151 | T3 harness test gaps part 3, TP-01..TP-08 | `7c60d8a` (11-11 23:23 UTC) | merge per D4 local gate (Y A-52; lead+local loop): T3 harness test gaps part 3, TP-01..TP-08 (light review (a), Y A-63). Tests-only addition under the Light review bullet (a); Fable reviews it in the wk04 roll-up. Lead's pre-push loop green on 9db8c9b. |

Confirmed from the diff: #151 adds one file, `tests/tools/test_t3_part3.py` (161 insertions, nothing deleted), and changes nothing else. Other tests-named week-4 PRs are not (a) PRs: #157 ("test(t2): runner flush mutants killed") also changes `tools/t2/local.py` and `tools/t2/smoke.py`, and #152 ("hardening tests") also changes `tools/t2/adjudicate.py` and `tools/t2/runner.py`; both merged on a full Fable sign-off and the full local-gate message. No (b) wording-only PR merged in week 4 under the light-review message.

Product lane (merge message says "product lane"): none. The product lane first appears in #177 (merged 2026-11-19 15:54 UTC); no week-4 merge message uses the words.

The day-file PRs of the week (#164, #174) merged on a Fable sign-off under the full local-gate or D4 message, so they are not light-review PRs; Fable's check of week 4's hour rows covers them.

## Hours (`hours_lint.py --report --week 4`, rows on main as of `76b7ae9`)

```text
week 4 (2026-11-08 to 2026-11-14)
item approval attended charged unattended budget delta
M1 2 22 24 0 0 +24
M4 39 269 308 0 0 +308
M5 0 89 89 0 0 +89
M6 4 54 58 0 0 +58
M7 23 1310 1333 0 0 +1333
M8 0 47 47 0 0 +47
A2 3 152 155 0 0 +155
Must through week 4: charged 3952 of 720 (+448.9%)
K6 (end of week 4): FIRES (+448.9% vs 20%)
K6a (end of week 6): not due
K6' (end of week 9): not due
```

The week-numbered FIRES and not-due lines are not the burn checks' triggers, which are A-0002's events (ADR-0014). The K6 line above says FIRES because it reads week 4's end; the K6 burn check ran at ADR-0027 (#146, 2026-11-11, when T1 and T3(2) were both logged) and did not fire.

Week 4's budget is a zero-minute bucket (`budget.csv`: `4,2026-11-08,2026-11-14,M1,0`), so each item's delta equals its charged minutes. All 186 rows are in 19 files under `docs/killlog/hours/wk04/`: 14 per-PR files (`PR-86.csv` to `PR-99.csv`, all dated 11-08) and the day files `lead-20261110.csv` to `lead-20261114.csv`. `hours_lint.py` with no arguments exits 0 on main.

## Day totals for Fable's check

Charged minutes per who, and the day's first and last charged window (from the rows' notes, UTC), against that day's merge times from the table. Fable's unattended minutes are not charged (week 4 has none).

| Day | Source | Rows | Charged opus | Charged engineer | Charged jeff | Charged total | Fable (unattended) | First charged window | Last charged window | Merges that day (UTC) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-08 | 14 PR files | 29 | 147 | 0 | 7 | 154 | 0 | 16:49 (`jeff-01`) | 21:35 (`opus-22`) | 14, 16:55 to 21:37 |
| 2026-11-10 | `lead-20261110.csv` | 52 | 247 | 0 | 19 | 266 | 0 | 15:20 (`jeff-01`) | 23:30 (`opus-44`) | 12, 15:43 to 23:28 |
| 2026-11-11 | `lead-20261111.csv` | 53 | 305 | 0 | 23 | 328 | 0 | 13:00 (`opus-01`) | 24:00 (`opus-46`) | 10, 13:45 to 23:45 |
| 2026-11-12 | `lead-20261112.csv` | 35 | 652 | 0 | 17 | 669 | 0 | 00:00 (`opus-01`) | 23:30 (`opus-30`) | 12, 00:10 to 23:21 |
| 2026-11-13 | `lead-20261113.csv` | 14 | 557 | 0 | 4 | 561 | 0 | 00:20 (`opus-01`) | 22:26 (`opus-10`) | 9, 01:12 to 20:30 |
| 2026-11-14 | `lead-20261114.csv` | 3 | 35 | 0 | 1 | 36 | 0 | 00:52 (`jeff-01`) | 01:27 (`opus-02`) | 2, 00:52 to 01:26 |

The six days total 2014 charged minutes, which matches the report (M1 24, M4 308, M5 89, M6 58, M7 1333, M8 47, A2 155). There are no rows or merges dated 11-09. `lead-20261111.csv`'s last window ends 24:00 and `lead-20261112.csv`'s first starts 00:00, so the midnight split loses no minute. `H-20261111-opus-16` charges 1 minute for the zero-length window 16:52-16:52, so with `opus-15` and `opus-17` it charges 25 minutes for the 24 from 16:41 to 17:05 (a row's minutes are its end minus its start). That is corrected with the rows named in the first Unmatched bullet above. No other charged bot-lead windows overlap on a day of week 4. Merges outside every bot window on a day: #121, #123, #124, #125 and #129 on 11-08 (see Unmatched).

## Week 4 in brief

- **T3(2):** RESULTS.md with the T3(0) and T3(1) lines and the week-4 budget row (#116), gate step 6b (#117), the shock harness (#118, #119), the calibration receipt and ADR-0023 (#120, Y A-50), then the scoring receipt, FAIL 6 of 12, and ADR-0024 declaring the transient outside the plan (#121, Y A-51).
- **T1:** the adapter, scoring and runner design (#122), `t1_stats.py` (#123, #125), the field adapter (#124), the scoring module (#126), the row reader and dev dry run (#127), the Mac runner with the unsealing guard (#128), the dev aggregates (#130, Y A-53), the exact-tie and runner-pin fixes (#137, #138, #140), the unsealing rule and record (#139 on Y A-59, ADR-0025 in #141 on Y A-60) and the receipt: T1 fails, ADR-0026 records K3 (#143, Y A-61).
- **Local gate:** the pre-push hook runs the local loop and D4 runs on the local gate until 2026-12-01 (#129, Y A-52), after Jeff's (c) on 11-08 (#126).
- **Process:** the daily hour file (#144, Y A-62), light review for tests and wording (#145, Y A-63), ADR-0027 (the K6 burn check does not fire, #146, Y A-64), the day-file transition wording (#148, Y A-65), `hours_lint`'s day-file date check and the Hypothesis ci profile (#147), the test run's git variables (#149) and the day files for 11-12 and 11-13 (#164, #174).
- **Deep-dive hardening:** gate hardening and boundary tests (#131, #132, #136), T3 receipt re-score and rule tests (#134, #135), and seven ADRs marked Accepted with frontier doc corrections (#133). The T3 fit tests tolerate BLAS last digits (#142), and T3 harness tests part 3 under light review (a) (#151).
- **T2:** the stage-4 CLI design (#150), amendment A-0005 (#153, Y A-72) with its record in ADR-0028 (#165, Y A-79), the probe kit (#154, Y A-73), runner and local-server hardening (#152, #155 to #157), the analysis and its receipt body (#158 to #162), a synthetic-reply fix (#163, Y A-78), probe receipts (#166), ADR-0029 on product direction (#167, Y A-85), the CLI outcome classifier and hosted call (#168 to #171, Y A-86 and A-87) and the capture reader and runner (#172, #173 on Y A-88).

## Open into week 5

- #92 (a dependabot bump of `astral-sh/setup-uv`, open since 11-01) and #142 (open on GitHub though main carries its commit; see Unmatched; closed 2026-12-02) were open at the week's end. #115 (a dependabot python-group bump, opened 11-08) was closed on 11-15.
- Fable minors carried by week-4 merges: #165's to the next prereg records PR, #166's to the next design-doc edit, #167's to the next edit of `docs/product-direction.md`, #169's bind the capture tool's review, and #171's bind the run harness (part 3), the design doc and A-0006.
- The T2 capture runner (#173) waits for Jeff's Mac run, at most 4 launches (Y A-80); week 5 opens with its first receipt (#176, Y A-80).
- K6a is next, when T1 and T2 are both logged (ADR-0027).
- This roll-up and week 3's were not opened by their Tuesdays; `docs/killlog/` has no `status-wk03.md` or `status-wk04.md` before them, and week 5's roll-up (`status-wk05.md`) was opened first.
