# Week-5 status (wk05, Sun 2026-11-15 to Sat 2026-11-21)

As of `74f678a` (2026-12-01 UTC). This is the weekly roll-up that A-37 (#66) asks for. Fable checks all of week 5's hour rows in this PR.

## Merges against the approval log (ADR-0011, Process)

`git log --first-parent` on main for merges whose GitHub merge time is in week 5 (UTC), newest first: 37 merges. "Local gate" is "merge per D4 local gate (Y A-52; lead+Fable+local loop)", Y A-52 being the standing approval (`H-20261108-jeff-07`). Every Fable row is unattended, so no charged minutes move.

| Commit | PR | Merged (UTC) | Approval in the message | Hour rows |
|---|---|---|---|---|
| `27392b0` | #213 | 11-21 01:37 | local gate, light review (Y A-52; lead+local loop); the title names Y A-100 | `H-20261121-opus-04` (added by #224); `H-20261121-jeff-01` (Y A-100) |
| `030bff4` | #211 | 11-21 00:30 | local gate, light review (Y A-52; lead+local loop) | `H-20261121-opus-01` |
| `7291e69` | #210 | 11-20 21:03 | Jeff's Y A-97 at 8d829b0, after Fable's sign-off on 8d829b0 | `H-20261120-jeff-01` (in advance), `H-20261120-jeff-03` (the Y), `H-20261120-opus-03` (merge), `H-20261120-fable-02` (sign-off) |
| `4de5ac7` | #209 | 11-19 23:50 | local gate | `H-20261119-opus-17`, `H-20261119-fable-15`, `-16` |
| `5bd2e89` | #208 | 11-19 23:24 | local gate | `H-20261119-opus-16`, `H-20261119-fable-14` |
| `f5110dc` | #206 | 11-19 20:02 | Jeff's Y A-96 at 1f09739, after Fable's sign-off on 1f09739 | `H-20261119-jeff-06` (in advance), `H-20261119-jeff-07` (the Y), `H-20261119-opus-15` (merge), `H-20261119-fable-13` (sign-off) |
| `3d33d9f` | #207 | 11-19 19:38 | local gate, light review (Y A-52; lead+local loop) | `H-20261119-opus-13` |
| `895735e` | #205 | 11-19 17:43 | delegated merge per D4, lead and Fable sign-off on ebe68b8 | `H-20261119-opus-10`, `H-20261119-fable-10` |
| `7ae28f6` | #204 | 11-19 16:55 | delegated merge per D4, lead and Fable sign-off on 8aa2a44 | `H-20261119-opus-09`, `H-20261119-fable-07` |
| `291b51a` | #195 | 11-19 16:28 | delegated merge per D4, lead and Fable sign-off on b492ce4 | `H-20261119-opus-08`, `H-20261119-fable-06` |
| `27d95a8` | #197 | 11-19 16:15 | merge per D4 product lane (lead+local loop); Fable signed 4d22e9c | `H-20261119-opus-08`; Fable `H-20261116-fable-18`, `-19` |
| `5b4f510` | #194 | 11-19 16:05 | merge per D4 product lane (lead+local loop); Fable signed b1455b1 | `H-20261119-opus-08`; Fable `H-20261116-fable-16`, `-17`, `-19` |
| `cea809b` | #177 | 11-19 15:54 | Jeff's Y A-95 at d0f76ed | `H-20261119-jeff-05` (the Y), `H-20261119-opus-07` (merge); wording checks `H-20261116-fable-08`, `-09`, `-10` |
| `6d345ab` | #203 | 11-19 15:49 | D4, lead and Fable sign-off 6063965 (local gate) | `H-20261119-opus-06`, `H-20261119-fable-04`, `-05` |
| `2bc300b` | #202 | 11-19 15:15 | D4, lead and Fable sign-off e06afbc (local gate) | `H-20261119-opus-05`, `H-20261119-fable-03` |
| `e022f6b` | #201 | 11-19 14:43 | D4, lead and Fable sign-off bea5732 (local gate) | `H-20261119-opus-03`, `H-20261119-fable-02` |
| `64f46f3` | #200 | 11-19 14:33 | HIGH-STAKES Y A-94 for 2815db7; D4 lead and Fable sign-off 2815db7 (local gate) | `H-20261119-jeff-02` (the Y, 14:33), `H-20261119-opus-03` (merge), `H-20261119-fable-01` |
| `0c20c8d` | #199 | 11-19 14:30 | D4, lead and Fable sign-off f034ca2 (local gate) | `H-20261119-opus-03`, `H-20261119-fable-01` (fix check); round 1 `H-20261116-fable-21` |
| `92afbce` | #198 | 11-16 17:51 | D4, lead and Fable sign-off 6a1aad3 (local gate) | `H-20261116-opus-18` (merge); Fable `H-20261116-fable-20` (review only, see Unmatched) |
| `b3c3d74` | #196 | 11-16 16:44 | D4, lead and Fable sign-off 624a2ca (local gate) | `H-20261116-opus-17`, `H-20261116-fable-18` |
| `de9bcf0` | #193 | 11-16 15:22 | D4, lead and Fable sign-off 457c491 (local gate) | `H-20261116-opus-16`; Fable `H-20261116-fable-15` (round 1 only, see Unmatched) |
| `a38d10c` | #192 | 11-16 14:58 | D4, lead and Fable sign-off bd862af (local gate) | `H-20261116-opus-16`, `H-20261116-fable-14` |
| `d33cc80` | #191 | 11-16 14:36 | D4, lead and Fable sign-off c1bb662 (local gate) | `H-20261116-opus-15`, `H-20261116-fable-13` |
| `d5dd815` | #190 | 11-16 14:03 | HIGH-STAKES Y A-93 for 6d54b45; D4 lead and Fable sign-off 6d54b45 (local gate) | `H-20261116-jeff-07` (the Y), `H-20261116-opus-13` (merge), `H-20261116-fable-12` |
| `3ffcfde` | #189 | 11-16 04:17 | Jeff's HIGH-STAKES Y A-92 for 42fc294, after Fable's round-3 sign-off; Y A-90 and A-91 lapsed with their heads | `H-20261116-jeff-03` (A-92), `H-20261116-jeff-01`, `-02` (A-90, A-91), `H-20261116-opus-08` (merge), `H-20261116-fable-07` |
| `5ef14f2` | #188 | 11-16 02:51 | local gate, Fable sign-off 9e69229 | `H-20261116-opus-05`, `H-20261116-fable-04` |
| `750e9e9` | #187 | 11-16 02:32 | local gate, Fable sign-off 38df186 | `H-20261116-opus-04`, `H-20261116-fable-03` |
| `18f2fc6` | #184 | 11-16 02:21 | local gate, Fable sign-off 10edfea (round 3) | `H-20261116-opus-03`, `H-20261116-fable-02`; 11-15 `H-20261115-fable-14`, `-15`, `-16` |
| `a93a0d1` | #186 | 11-16 02:21 | local gate, Fable sign-off ecb3b49 | `H-20261116-opus-03`, `H-20261116-fable-02` |
| `fdf920d` | #182 | 11-15 23:09 | local gate, Fable sign-off 6838b4d (round 5) | `H-20261115-opus-15`, `H-20261115-fable-16` |
| `e2c2b89` | #185 | 11-15 22:25 | local gate, Fable sign-off 9a2c851 | `H-20261115-opus-14`, `H-20261115-fable-15` |
| `329db89` | #183 | 11-15 21:13 | local gate, Fable sign-off 14a857a | `H-20261115-opus-13`, `H-20261115-fable-14` |
| `06e38c1` | #181 | 11-15 19:19 | local gate, Fable sign-off b17ff8e after three rounds | `H-20261115-opus-11`, `H-20261115-fable-11` |
| `b93660e` | #180 | 11-15 18:18 | delegated merge per D4 (lead), light review, hour rows only; local gate (Y A-52; lead+local loop) | `H-20261115-opus-08` |
| `ddc217b` | #179 | 11-15 18:07 | local gate, Fable sign-off ddb2e21 (static review) | `H-20261115-opus-08`, `H-20261115-fable-08` |
| `c9435f5` | #178 | 11-15 17:43 | Jeff's Y A-89, Fable sign-off e8e66f9 after three rounds | `H-20261115-jeff-02` (the Y, 17:43), `H-20261115-opus-07` (merge), `H-20261115-fable-05` |
| `35abde4` | #176 | 11-15 17:43 | local gate, Fable sign-off 98d35bf | `H-20261115-opus-07`, `H-20261115-fable-06` |

Every cited Y has a `jeff-approval` row: A-89, A-92, A-93, A-94, A-95, A-96 and A-97, plus the lapsed A-90 and A-91. Every local-gate and D4 merge has the bot-lead row that names it, and every merge that needed Fable has a Fable review row in its window, except the two rows named under Unmatched. The four hour-row-only PRs (#180, #207, #211, #213) match their bot-lead row alone.

Unmatched:

- #193 (Fable sign-off 457c491, round 1 not signed, B-1 to B-3 fixed) and #198 (sign-off 6a1aad3, two rounds not signed): the Fable rows end at round 1 (`H-20261116-fable-15`, 3 minutes; `H-20261116-fable-20`, 10 minutes). No row records the fix check and the sign-off, and no row names #193 as merged (its merge sits inside `H-20261116-opus-16`, 14:58-16:35 UTC).
- #184: `H-20261115-fable-14` signed `3d40327`, a sign-off later pushes voided; `H-20261115-fable-15` and `-16` are the next rounds, on `0bd5a53` and `788eab1`, both not signed; `H-20261116-fable-02` is the round-3 sign-off on `10edfea`, the merged head its message cites (`gh pr view 184`). `H-20261115-opus-15` records "#184 fixes". Matched.
- #213's merge row (`H-20261121-opus-04`) was added late, by #224.
- Y A-98 and A-99 (`H-20261120-jeff-02`, given in advance) and Y A-100 (`H-20261121-jeff-01`) approve actions, not a week-5 merge; A-98 and A-99 are used on 2026-12-01 (T6(i) run 1, the T4 run; `H-20261201-jeff-01`, `-02`). #213's title names A-100, but its merge message cites A-52 only.

## PRs Fable reviews in this roll-up

Light review under (a) tests or (b) wording (CONTRIBUTING, Light review for tests and wording): none. No week-5 merge message is the light-review one for a tests-only or wording-only PR. #184 (tests: hours_draft HD-04..HD-13) is tests-only but merged on a Fable sign-off under the full local-gate message, so it is listed in Unmatched above, not here.

Product lane (merge message says "product lane"):

| PR | Title | Merge commit | Merge message |
|---|---|---|---|
| #194 | kit: bindline cards measure, templates and the AP worked example | `5b4f510` | merge per D4 product lane (lead+local loop). Fable signed b1455b1; 0cc995c adds only the merge of main (cli.py dispatch kept from main, measure added). Local loop green on 0cc995c. |
| #197 | audit: overrides with a named approver | `27d95a8` | merge per D4 product lane (lead+local loop). Fable signed 4d22e9c; 6e3e23f adds only a clean merge of main. Local loop green on 6e3e23f. |

The light-review hour-row PRs (#180, #207, #211, #213) are not (a) or (b); Fable's check of week 5's hour rows covers them.

## Hours (`hours_lint.py --report --week 5`, rows on main as of `74f678a`)

```text
week 5 (2026-11-15 to 2026-11-21)
item approval attended charged unattended budget delta
M1 0 0 0 0 0 +0
M7 3 156 159 52 0 +159
M8 3 517 520 211 0 +520
A2 15 379 394 267 0 +394
Must through week 5: charged 5025 of 720 (+597.9%)
K6 (end of week 4): not due
K6a (end of week 6): not due
K6' (end of week 9): not due
```

The week-numbered FIRES and not-due lines are not the burn checks' triggers, which are A-0002's events (ADR-0014). K6 ran at ADR-0027, K6a at ADR-0031 (did not fire), and K6′ at ADR-0033 (#225, did not fire; T1's A1 slot not taken).

## Day totals for Fable's check

Charged minutes per who, and the file's first and last window (from the rows' notes, UTC), against that day's merge times from the table. Fable's unattended minutes are not charged.

| Day file | Rows | Charged opus | Charged jeff | Charged total | Fable (unattended) | First window | Last window | Merges that day (UTC) |
|---|---|---|---|---|---|---|---|---|
| `lead-20261115.csv` | 34 | 317 | 3 | 320 | 216 | 15:05 (`opus-01`) | 23:28 (`opus-15`) | 8, 17:43 to 23:09 |
| `lead-20261116.csv` | 48 | 357 | 7 | 364 | 181 | 00:45 (`opus-01`) | 18:28 (`opus-20`) | 11, 02:21 to 17:51 |
| `lead-20261119.csv` | 40 | 305 | 7 | 312 | 107 | 13:23 (`opus-01`) | 23:51 (`opus-17`) | 15, 14:30 to 23:50 |
| `lead-20261120.csv` | 8 | 26 | 3 | 29 | 13 | 13:00 (`opus-01`) | 21:03 (`opus-03`) | 1, 21:03 |
| `lead-20261121.csv` | 7 | 47 | 1 | 48 | 13 | 00:13 (`opus-01`) | 01:37 (`opus-04`) | 2, 00:30 and 01:37 |

The five files total 1073 charged minutes, which matches the report (M7 159, M8 520, A2 394). There are no 11-17 or 11-18 files, and no merge landed on those days. A window crossing midnight is split in the files.

## Week 5 in brief

- **A-0006, gate first:** #189 (prereg amendment A-0006, on Jeff's Y A-92) cancelled T2 and T5 and set T6(i) without M9 and T4 on the quickstart. #190 recorded it (tag `prereg-v1-a6`, ADR-0030, Y A-93). #206 cancelled T6(ii) and T7 (Change 5, Y A-96).
- **T2 close-out:** capture receipts C-1 and 2 (#176, #185) and the capture's control call (#178, Y A-89) merged before the cancellation.
- **Gate and kit:** deployment task classes and owner roles in the rules folder (#191, #192), the money-units and realized-savings work (#201, #202), the evidence-card kit and audit controls (#193 to #198) and carried minors (#199).
- **K6a:** ADR-0031, the K6a burn check does not fire, merged with the 11-16 day file on Y A-94 (#200).
- **T6(i) and T4:** the defect-plan generator and runner (#203 to #205, #208), the T4 runner and the hand-started T4 job (#209, #210).
- **Process and settings:** the high-stakes Y list and delegated decisions (#177, Y A-95), deny rules for data and credential reads and environment dumps (#179, #183), the steward skill (#181), the hours_draft tool and tests (#182, #184), the gate quickstart (#187, #188).
- **Hours:** day files for 11-14, 11-15, 11-16, 11-19, 11-20 and 11-21 (#180, #186, #200, #207, #211, #213).

## Open into week 6

- #212 (T6(i) run 1's seed list and ADR-0032, signed by Fable on its fixed head) was open at the week's end; it waits on the Actions minutes reset and Jeff's Y A-98.
- T6(i) run 1 and the T4 run wait for CI, which needs Actions minutes. Y A-100 was given for billing them before the 12-01 reset; `H-20261121-opus-03` records that billing was not yet live.
- No hour rows fall after 01:37 UTC on 11-21 (Jeff, 2026-12-01); the 11-22 file arrived late, with #224 (week 6).
- This roll-up was due by Tuesday 2026-11-24 and is late: the lead sessions stopped between 11-22 and 12-01 while Actions minutes were spent.
- The week 3 and week 4 roll-ups are still owed: `docs/killlog/` holds only `status-wk01.md` and `status-wk02.md` before this file, and no PR adds them. Week 4's carries the batch review of its light-review (a) PRs, such as #151.
