# Week-7 status (wk07, Sun 2026-11-29 to Sat 2026-12-05)

As of `31c6ce7` (2026-12-06 UTC). This is the weekly roll-up that A-37 (#66) asks for. Fable checks all of week 7's hour rows in this PR.

Week 7's rows are in four day files (12-01, 12-02, 12-03, 12-05). The 12-03 rows after 21:24 and the whole 12-05 file rode #268 (merged 2026-12-06 16:38 UTC, in week 8) as the Daily hour file para allows.

## Merges against the approval log (ADR-0011, Process)

`gh pr list --state merged` for merges whose GitHub merge time is in week 7 (UTC), newest first: 50 merges, 15 on 12-01, 24 on 12-02 and 11 on 12-03; none on 11-29, 11-30, 12-04 or 12-05. The first is #212 (12-01 00:32 UTC); the last is #264 (12-03 23:52 UTC). The next merge is #265 (12-06 16:23 UTC), in week 8. "Approval in the message" is read from each squash-merge message body (`git log --format=%B -1 <commit>`). Where a message says only "delegated merge per D4 (lead+Fable)", it cites no sha.

| Commit | PR | Merged (UTC) | Approval in the message |
|---|---|---|---|
| `b0e8ba3` | #264 | 12-03 23:52 | Jeff's Y A-113 at ebeee06; Fable SIGN-OFF ebeee06; ci-ok green on ebeee06 |
| `f9ddf83` | #261 | 12-03 23:28 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF f1208e7; ci-ok green on f1208e7 |
| `d579176` | #263 | 12-03 23:28 | Jeff's Y A-112 at ecdc109; Fable SIGN-OFF ecdc109; ci-ok green on ecdc109 |
| `33a1ffb` | #262 | 12-03 22:52 | Jeff's Y A-111 at c311d87; Fable SIGN-OFF c311d87; ci-ok green on c311d87 |
| `2805c39` | #260 | 12-03 21:45 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 854d191; ci-ok green on 854d191 |
| `baf3d7d` | #259 | 12-03 21:23 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF c313da6; ci-ok green on c313da6 |
| `1db1ead` | #258 | 12-03 21:14 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 9d533f3; ci-ok green on 9d533f3 |
| `0d9a9b6` | #257 | 12-03 20:53 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF fc3d8f9; ci-ok green on fc3d8f9 |
| `a5e53b2` | #256 | 12-03 20:46 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 7787de2; ci-ok green on 7787de2 |
| `29dcfcf` | #255 | 12-03 20:26 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 9b09c30; ci-ok green on 9b09c30 |
| `384d827` | #253 | 12-03 20:11 | Jeff's Y A-110 at aa29b8b; Fable SIGN-OFF aa29b8b; ci-ok green on aa29b8b |
| `4147a83` | #254 | 12-02 18:24 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 0d7fc73; ci-ok green on 0d7fc73 |
| `25c0a67` | #251 | 12-02 17:26 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 63e8b5b; ci-ok green on 63e8b5b |
| `8e35cf9` | #252 | 12-02 16:51 | merge per D4 product lane (lead+ci-ok); lead sign-off 05aee86; ci-ok green on 05aee86 |
| `1687c52` | #250 | 12-02 16:32 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF e67c867; ci-ok green on e67c867 |
| `0838209` | #249 | 12-02 16:01 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF db272e1; ci-ok green on db272e1 |
| `2be58ab` | #248 | 12-02 15:57 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 4b3ef9c; ci-ok green on 4b3ef9c |
| `e2391ee` | #247 | 12-02 15:11 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 7515c1d; ci-ok green on 7515c1d |
| `bf6c1ad` | #246 | 12-02 14:44 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF cc70d8e; ci-ok green on cc70d8e |
| `12dab9f` | #245 | 12-02 14:15 | Jeff's Y A-109 at 46e68e8; Fable SIGN-OFF 46e68e8; ci-ok green on 46e68e8 |
| `fe426cc` | #244 | 12-02 06:43 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 68594da; ci-ok green on 68594da |
| `ee2d287` | #243 | 12-02 06:23 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 8c1a03e; ci-ok green on 8c1a03e |
| `2f3d556` | #242 | 12-02 06:06 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF b8a41e3; ci-ok green on b8a41e3 |
| `e1ac60f` | #241 | 12-02 04:53 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 90eb9b6; ci-ok green on 90eb9b6 |
| `7b7c95a` | #92 | 12-02 04:21 | Jeff's Y A-108 at 22872de; Fable SIGN-OFF 22872de; ci-ok green on 22872de |
| `e6c219b` | #240 | 12-02 03:08 | merge per D4 product lane (lead+ci-ok); no sha in the message |
| `0f449d3` | #239 | 12-02 02:56 | delegated merge per D4 (lead+Fable); no sha in the message |
| `c76022d` | #238 | 12-02 02:25 | delegated merge per D4 (lead+Fable); no sha in the message |
| `c4da1b0` | #237 | 12-02 02:12 | delegated merge per D4 (lead+Fable); no sha in the message |
| `1c6874b` | #236 | 12-02 01:56 | delegated merge per D4 (lead+Fable); no sha in the message |
| `8cbc422` | #235 | 12-02 01:28 | delegated merge per D4 (lead+Fable); no sha in the message |
| `9a2f13b` | #234 | 12-02 01:21 | delegated merge per D4 (lead+Fable); no sha in the message |
| `927b355` | #233 | 12-02 00:56 | delegated merge per D4 (lead+Fable); no sha in the message |
| `d6063b5` | #232 | 12-02 00:50 | delegated merge per D4 (lead+Fable); no sha in the message |
| `76b7ae9` | #231 | 12-02 00:26 | delegated merge per D4 (lead), hour rows only; no Fable |
| `164da26` | #230 | 12-01 19:41 | delegated merge per D4 (lead+Fable); no sha in the message |
| `46864cf` | #229 | 12-01 18:33 | Jeff's Y A-107 at 16ada3a; Fable SIGN-OFF 16ada3a; ci-ok green on 16ada3a |
| `45bba14` | #228 | 12-01 17:12 | delegated merge per D4 (lead+Fable); no sha in the message |
| `1e02452` | #227 | 12-01 14:06 | delegated merge per D4 (lead+Fable); no sha in the message |
| `fdbc9ba` | #226 | 12-01 14:06 | delegated merge per D4 (lead+Fable); no sha in the message |
| `74f678a` | #225 | 12-01 13:48 | Jeff's Y A-105 at c9ab5bf; Fable SIGN-OFF c9ab5bf; ci-ok green on c9ab5bf |
| `b1dc258` | #224 | 12-01 13:22 | delegated merge per D4 (lead+Fable); no sha in the message |
| `185a520` | #223 | 12-01 05:30 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF 2f9a2f2; ci-ok green on 2f9a2f2 |
| `1ef4859` | #222 | 12-01 05:18 | delegated merge per D4 (lead+Fable); Fable SIGN-OFF ee7cd49; ci-ok green on ee7cd49 |
| `a5f2813` | #221 | 12-01 05:04 | Jeff's Y A-104 at cf3cff6; Fable SIGN-OFF cf3cff6; ci-ok green on cf3cff6 |
| `dc76b2a` | #220 | 12-01 04:42 | none cited |
| `a39bed2` | #219 | 12-01 04:32 | title says "Jeff's Y", no number |
| `f96b88a` | #218 | 12-01 04:25 | Jeff's Y A-102 named in the squashed commit text |
| `2740aa1` | #216 | 12-01 03:31 | Jeff's Y A-101 named in the squashed commit text |
| `0532241` | #212 | 12-01 00:32 | none cited |

Jeff's Y against the `jeff-approval` rows (`docs/killlog/hours/wk07/lead-2026120*.csv`). Every Y cited in a week-7 merge message has a row dated that day, and the row's time is at or before the merge:

| Y | PR | Row | Row time (UTC) | Merge (UTC) |
|---|---|---|---|---|
| A-101 | #216 | `H-20261201-jeff-03`, `-14` | 01:42, 03:31 | 03:31 |
| A-102 | #218 | `H-20261201-jeff-04`, `-20` | by 04:16, 04:25 | 04:25 |
| A-103 | #219 | `H-20261201-jeff-05`, `-22` | 04:32 | 04:32 |
| A-104 | #221 | `H-20261201-jeff-06` | 05:01 | 05:04 |
| A-105 | #225 | `H-20261201-jeff-28` | 13:43 | 13:48 |
| A-107 | #229 | `H-20261201-jeff-32` | 18:33 | 18:33 |
| A-108 | #92 | `H-20261202-jeff-02` | 04:21 | 04:21 |
| A-109 | #245 | `H-20261202-jeff-05` | 14:14 | 14:15 |
| A-110 | #253 | `H-20261203-jeff-01` | 20:11 | 20:11 |
| A-111 | #262 | `H-20261203-jeff-03` | 22:52 | 22:52 |
| A-112 | #263 | `H-20261203-jeff-04` | 23:22 | 23:28 |
| A-113 | #264 | `H-20261203-jeff-05` | 23:45 | 23:52 |

The sha in each message that carries both a Y and a Fable SIGN-OFF is the same sha, and each row's text names the head the Y was given at where it names one (#221 at cf3cff6, #225 at c9ab5bf, #229 at 16ada3a, #92 at 22872de, #245 at 46e68e8, #253 at aa29b8b, #262 at c311d87, #263 at ecdc109, #264 at ebeee06). Y A-98 (T6(i) run 1, `H-20261201-jeff-01`) approves both the run and #212's merge (ADR-0032, line 3). A-99 (the T4 run, `-02`) and A-106 (the T4 final run, `-30`) approve runs, not a week-7 merge.

Mismatches, listed and not resolved:

- #212 (`0532241`, a merge commit, "Merge pull request #212"): the message cites no approval. The log has Y A-98 at 00:15 UTC for "T6(i) run 1" (`H-20261201-jeff-01`) and a hands-on row "#212 merged and CI started on main" at 00:32 (`H-20261201-jeff-08`). ADR-0032, the file #212 merged, says at line 3 that it "merges on Jeff's Y A-98, given in advance on 2026-11-20 and confirmed on this PR's head" (`H-20261120-jeff-02`, then `H-20261201-jeff-01` at 00:15), so A-98 covers the merge; only the message omits it.
- #220 (`dc76b2a`): the message cites no approval, no sha and no Fable sign-off; it names Fable #217 B-3 as the source of its deny rules. The log has "Yes, do both": merge #220 when green (`H-20261201-jeff-24`, 04:42 UTC) and a hands-on merge row (`-25`, 04:42). It adds deny rules and removes none, its message says. Row `H-20261201-fable-09` records Fable's SIGN-OFF at `e59a7fe`, #220's head.
- #219 (`a39bed2`): the title says "Jeff's Y" with no number. The matching row is Y A-103 (`H-20261201-jeff-05`, 04:32 UTC), "#219 deny rules lifted". The message has no sha.
- #216 (`2740aa1`) and #218 (`f96b88a`): each names its Y (A-101, A-102) in the squashed first-commit text only, with no sha in the message. The A-102 row names #218 at 4eed4e1; the merge head is not in the message.
- #240 (`e6c219b`): a product-lane message that cites no lead sign-off sha and no ci-ok sha. #252's message cites both.
- #224, #226, #227, #228, #230 and #232 to #239 say "delegated merge per D4 (lead+Fable)" with no Fable SIGN-OFF sha. Each has a Fable row whose SIGN-OFF sha equals the PR's head on GitHub, so the gap is in the message only (Fable, #280 review). #228, a D4 merge, also touched `.claude/settings.json` (five deny rules added, none removed) and `CONTRIBUTING.md` (a time and row id added to the A-104 citation); neither is a high-stakes change. #231 says "(lead)" and is an hour-row PR.

No other merge cites a Y. The other `jeff-approval` rows are hands-on rows and working go-aheads ("keep pushing", "Yeah", "you run it on a session on my mac"), which approve no merge. The hands-on rows for #215 and #217 are for PRs closed without a merge.

## PRs Fable reviews in this roll-up

Light review under (a) tests or (b) wording (CONTRIBUTING, Light review for tests and wording): none. No week-7 merge message is the light-review one for a tests-only or wording-only PR.

Product lane (merge per D4 product lane, lead plus ci-ok, no Fable review at merge), merged in week 7:

- #240 (`e6c219b`, 12-02 03:08 UTC): the task-classes message bound, the OK line pin and two format characters (#239 n-1 to n-3).
- #252 (`8e35cf9`, 12-02 16:51 UTC): a test that the gate fails closed on one malformed card, rules, events or task-class file (R-7).

#266 (docs and test minors: video script c-1, c-2; HC-09 covers ProcessLookupError) merged on 12-06 16:23 UTC, so it is a week-8 PR and goes to week 8's roll-up.

One hour-row PR merged under the lead-only light review (Y A-37): #231 (`76b7ae9`, 12-02 00:26 UTC). Fable checks its rows with the rest of week 7's hour rows, as the Weekly roll-up para says, so it is listed here for the record and is not an (a) or (b) PR.

## Hours (`hours_lint.py --report --week 7`, rows on main as of `31c6ce7`)

```text
week 7 (2026-11-29 to 2026-12-05)
item approval attended charged unattended budget delta
M1 0 0 0 0 0 +0
M7 2 44 46 43 0 +46
M8 14 116 130 45 0 +130
M13 8 362 370 295 0 +370
A2 23 514 537 246 0 +537
Must through week 7: charged 6126 of 720 (+750.8%)
K6 (end of week 4): not due
K6a (end of week 6): not due
K6' (end of week 9): not due
```

The week-numbered FIRES and not-due lines are not the burn checks' triggers, which are A-0002's events (ADR-0014). This week's output has no FIRES line. K6′ ran at ADR-0033 (#225, merged 12-01 13:48 UTC, did not fire; T1's A1 slot not taken).

## Day totals for Fable's check

Minutes by mode, from the four wk07 day files (a short script over the CSV columns `mode`, `minutes`, `charged`). Bot-attended and approval minutes are charged; unattended (Fable and research agents) are not.

| Day file | Rows | Bot-attended | Approval | Charged total | Unattended | Merges that day (UTC) |
|---|---|---|---|---|---|---|
| `lead-20261201.csv` | 85 | 381 | 33 | 414 | 152 | 15 (#212 to #230) |
| `lead-20261202.csv` | 78 | 428 | 6 | 434 | 364 | 24 (#231 to #254 and #92, less #253) |
| `lead-20261203.csv` | 37 | 173 | 5 | 178 | 77 | 11 (#253 to #264, less #254) |
| `lead-20261205.csv` | 10 | 54 | 3 | 57 | 36 | none |
| Week 7 | 210 | 1036 | 47 | 1083 | 629 | 50 |

The week totals equal the lint output: attended 1036 (44 + 116 + 362 + 514), approval 47 (2 + 14 + 8 + 23), charged 1083 and unattended 629.

There are no files for 11-29, 11-30 and 12-04, so those days have no row. No merge was made on them.

## Week 7 in brief

- The merge backlog from the Actions reset cleared on 12-01: T6(i) run 1 (#212, #216, 40 of 40), the T4 first run (#218) and the final T4 run (#229); ADR-0033, the K6′ check does not fire (#225); and the settings rules that let the lead merge with the head pinned (#219 to #223, Y A-103 and A-104).
- Stage 13 exited (#246) with the self red-team ledger, and the red-team pass 1 fixes went in: #247 design, #248 (F-2), #249 (F-3, F-4), #251 (G-11, F-1, F-5), #252 (R-7) and ADR-0035 (#254).
- Stage 14 exited, as ADR-0037 says at `f9ddf83`: WRITEUP (#255), the README chart (#256), the ledger marks (#257), product checkpoint 2 (#258) and G-06's wording (#259). T6(i) read as a check, not evidence (#253, Y A-110).
- T6(i) run 2 is pass 40 of 40 at the freeze-candidate code (#263, Y A-112, inputs frozen by ADR-0036, #262, Y A-111). The video script merged (#261).
- The demo was frozen by ADR-0037 (#264, Y A-113, freeze commit `b0e8ba3`). T4's re-run at the freeze commit started on 12-03 with the runner step at `b0e8ba3` (`H-20261203-opus-12`, receipt commit 97aa3e6); the machine step ran on the cloud session VM on 12-05 (8b941bc, `H-20261205-opus-02` to `-04`). Its RESULTS PR (#265) merged on 12-06, so it falls in week 8.
- Smaller PRs: the TOML and output-line hardening run #232 and #235 to #240, the spine retrospective (#243), ADR-0034 (#245, Y A-109), the dependency bumps (#233, #92 on Y A-108) and the week-3 to week-6 roll-ups (#226, #227, #234).

## Open into week 8

- Stage 15 exited on 12-06, in week 8: the T4 re-run RESULTS (#265) and K7 cleared (#269). #266 (video script minors) and #268 (hour rows, 35 rows) merged the same day.
- Stage 16 started on ADR-0038 (#270, Y A-115). Its PRs merged on 12-06, in week 8: #271 to #279, that is the T4 hash pin (#271), notices and SBOM (#272), the model adapter protocol (#273), the synthetic sample (#274), `bindline view` (#275), the wheel and Docker image (#276), the guides (#277) and the minors (#278, #279). ADR-0038 itself (#270) is in week 8.
- Week 8's day file adds the `budget.csv` row 8.
