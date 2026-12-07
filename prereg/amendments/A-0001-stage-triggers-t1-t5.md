# A-0001: stage triggers for T1's n and the T5 setting

- **ID:** A-0001 · **Amends:** `prereg-v1` (commit `a3f666d6d9bc289fef2a9773a6508538db18b803`, ADR-0010) · **New tag:** `prereg-v1-a1`
- **Date (UTC):** 2026-10-21
- **Proposer:** the build lead (Opus), on Jeff's decision relayed 2026-10-21 04:07 UTC (2026-10-20 22:07 MT), verbatim: "Amend the frozen dates now (narrow), strip usernames from the export". The second clause concerns the field-panel export (PR-14), and this amendment does not rule on the export. Change 3 is on Jeff's later decision, relayed to the build lead on 2026-10-21: YES to Fable's question on PR #27 (PR-14), keying T1's eligibility by an HMAC repository id in this amendment, under its own export-only key and not the pull key `BINDLINE_PULL_KEY`.
- **Refute-first review:** Fable. Fable writes its review outside the repository, and the operator posts it as a comment on the PR that carries this file, before the merge. The review is not part of this file, so this file's hash does not change when it is posted. The operator supplies its text then, and the follow-up PR that records the tag commits it under `prereg/reviews/`. No tag `prereg-v1-a1` is signed without it, and no scored run of T1 or T5 starts without it (COMMON §6).
- **Approval:** Jeff's HIGH-STAKES Y on request A-23, relayed as "Y A-23", as the merge approval of the PR that carries this file; Jeff then signs `prereg-v1-a1` on the merge commit on his Mac (`prereg/README.md`, Amend).

Tests affected: T1, T5

## Reason

D5: on 2026-10-21 at 03:01 UTC Jeff decided "lets not set dates, rather let the build progress based on build speed" (quoted in ADR-0014 and `docs/roadmap.md`, PR #28). Two frozen rules are fixed by calendar. T1 fixes n "at the end of week 2", which is Saturday 2026-10-31 because weeks after week 1 run Sunday to Saturday (T5 line 164). T5 dates its setting to week 5, Sunday 2026-11-15 to Saturday 2026-11-21, and words ten more timing phrases by week 5. Done on other dates without an amendment, either could void its test (COMMON §5 item 5; T5 Allowed deviations). Changes 1 and 2 replace those timings with event triggers. Change 3 keys T1's committed eligibility files by an HMAC repository id, because the frozen text would commit owner names, which are GitHub usernames, against D3. Nothing else changes.

## How the triggers are stated

Each trigger is an event and stands on its own. The roadmap stage named beside it is the one in `docs/roadmap.md` as proposed in PR #28 (head `807b683`), given as a cross-reference only. If the roadmap's names, numbers or wording change, or it is not merged, the event governs.

## Change 1: when T1 fixes n (T1 Threshold, line 24)

- **Before:** "**Sample size (K1).** n is the number of eligible repositories before the split, dev and holdout together, at the end of week 2. The holdout has n_h = n − ⌊0.3·n⌋ repositories. Both are reported."
- **After:** "**Sample size (K1).** n is the number of eligible repositories before the split, dev and holdout together, counted when the eligibility funnel is complete: every step-0 candidate is either eligible or removed at a named funnel stage (Eligibility steps 1–5, Allowed deviations 1 and 2), and `eligible_repos.csv` is written. n is the count of its eligible rows, fixed by that file's SHA-256 in the split ADR, before the split is drawn; K1 is decided on it. The holdout has n_h = n − ⌊0.3·n⌋ repositories. Both are reported."
- **Roadmap:** stage 3, "M3 Field panel", whose done-when lines put "the eligibility funnel has run and n is logged (**K1**)" before "the split is drawn".
- **What moves.** The trigger moves when n is counted, not what it counts. The candidates come from the pinned AIDev table (T1 line 40), the pull's manifest is committed before the split (line 35), and a re-pull is itself an amendment.
- **Cut-off.** Line 24 sits under Threshold. Because n sizes the split, this amendment holds itself to the earlier cut-off COMMON §6 sets for T1's Data rules: it is primary only because no split has been drawn.
- **COMMON §7.** Its K1 row ("End of week 2") is not edited. T1's own text governs T1 (COMMON line 5), and the kill rules are the roadmap's (COMMON §7, first sentence).

## Change 2: when the T5 setting runs (T5 procedure item 6, steps 5–9)

**The T5 setting**, as used in the replacements below, is T5 procedure item 6, steps 5–9.

- **Start:** when Jeff starts it, and not before the signed tag `prereg-v1-a1` is pushed. The start is logged in the kill-log when it happens: one `jeff-approval` hour row with the UTC time and the words "T5 setting started", merged to `main` before step 5 begins. The step-9 ADR quotes that row's `entry_id` and time.
- **End:** when the step-9 ADR is merged to `main`: the one ADR that logs the hashes of the qualification record, S0 and the skeptic's prior, in the order of steps 6–8, with the setters' signatures to item 7. **The setting hashes** are those three hashes.
- **Before M9:** the step-9 ADR is merged before any M9 generator code, M9 parameter file or simulation output is merged to `main`. This is item 6's frozen order, stated as an event: after the setting "come" M9 with the hash of the author's prior, the T5 code hash, the reveal ADR and the scored run (T5 lines 172–176).
- **Roadmap:** the "T5 setting" sub-stage, side by side with stages 8 ("M7 Lab harness, T2 scored run, cards; spine retrospective") and 9 ("M8 Gate core"). Its ADR is an entry criterion of stage 10 ("M9 generator and T7; M12 T6(i) and T6(ii) generation").

**Order kept; the unseal is unchanged.** The reveal is still triggered by the T5 code hash being in the kill-log, and by nothing earlier. Line 5 and item 4 (lines 72 and 129) keep the sealed texts from the build lead until then. Line 175 puts the reveal ADR after the T5 code hash, void 2 (line 243) voids a reveal before it, and Roles and blinding (line 271) triggers the reveal on it. The whole order stands: the setting hashes, then M9 with the hash of the author's prior, then the T5 code hash, then the reveal ADR, then the scored run on seeds 5001–5050 (lines 172–176; voids 1, 2, 5, 11 and 13). This amendment gives the reveal no calendar or stage trigger of its own. In the roadmap the reveal and the scored run fall in stage 12 ("M11 T5"), after the T5 code hash is logged.

**Replacements.** Each row quotes the frozen words and the words that replace them. The rest of each line is unchanged.

| T5 line | Before | After |
|---|---|---|
| 4 (Scheduled) | "committed by hash in week 5, before any T5 code" | "committed by hash in the T5 setting, before any T5 code" |
| 77 (required contents, item 6) | "Week 5: the listed sources are read" | "In the T5 setting: the listed sources are read" |
| 114 (item 2) | "No amendment may set S0 in week 5." | "No amendment may set S0 during the T5 setting." |
| 127 (item 4, setters) | "the listed sources (from week 5)" | "the listed sources (from the start of the T5 setting)" |
| 128 (item 4, Research) | "before the week-5 hashes are logged" | "before the setting hashes are logged" |
| 145 (item 5) | "This is a third week-5 sealed text" | "This is a third sealed text of the T5 setting" |
| 164 (item 6) | "Week 5, Sunday 2026-11-15 to Saturday 2026-11-21 (weeks after week 1 run Sunday to Saturday; Jeff, 2026-10-20):" | "The T5 setting, from Jeff's start to the merge of the step-9 ADR (A-0001):" |
| 182 (item 7) | "Before the week-5 hashes are logged" | "Before the setting hashes are logged" |
| 250 (void 9) | "before the week-5 hashes were in the kill-log" | "before the setting hashes were in the kill-log" |
| 268 (Roles and blinding) | "the qualification record, S0 and the skeptic's prior, in week 5" | "the qualification record, S0 and the skeptic's prior, in the T5 setting" |
| 273 (Known exposure) | "disclosed here for the week-5 setting" | "disclosed here for the T5 setting" |

Line 63's "the dates of week 5 (item 6)" records a past edit, not a rule, and is unchanged. Lines 114 to 182 are in the procedure the Grok Bot lead wrote. This amendment changes only their timing words, on Jeff's decision, as the build lead did for item 6's dates with Jeff's approval of 2026-10-20 (line 63). It was written without opening, quoting or checking any sealed text.

## Change 3: T1 eligibility keyed by `repo_hid` (T1 lines 44 and 130)

- **Why.** D3 keeps every owner and repository name on Jeff's Mac. The funnel writes one row per step-0 candidate to `eligible_repos.csv` (committed as `data-manifests/eligible_repos.csv`), and line 130 lists deviation-2 exclusions in it by name, so the frozen text would commit every candidate's owner and name.
- **The id.** `repo_hid` is 64 lower-case hex: HMAC-SHA-256 keyed by the bytes of the environment variable `BINDLINE_EXPORT_KEY` (at least 32 bytes), over the UTF-8 bytes of `repo:` followed by the repository key of line 44 (the lower-cased `owner/name` of the AIDev `repo_url`, never a name returned by the pull). It is named `repo_hid` so that it cannot be read as AIDev's `repo_id` column, which line 44 says T1 does not use; `repo_hid` is not that column and is not computed from it.
- **The key.** `BINDLINE_EXPORT_KEY` is export-only: it is used only to write `repo_hid`, and it is not `BINDLINE_PULL_KEY`. It is never committed, never printed and never leaves Jeff's Mac. It is fixed for T1: it is not rotated or replaced before T1's `RESULTS.md` line, and a replacement is an amendment.
- **Line 44, Before:** "**Repository key.** Throughout T1, a repository in `all_pull_request` is the lower-cased `owner/name` of its `repo_url`. `repo_id` is not used: 2,499 rows have a null `repo_id`, and every row has a `repo_url`. The step-0 counts in this file were measured with this key."
- **Line 44, After:** "**Repository key.** Throughout T1, a repository in `all_pull_request` is the lower-cased `owner/name` of its `repo_url`. `repo_id` is not used: 2,499 rows have a null `repo_id`, and every row has a `repo_url`. The step-0 counts in this file were measured with this key. In `eligible_repos.csv` and every other committed file of the eligibility funnel or the split, a repository is written only as its `repo_hid`, the HMAC-SHA-256, under the export-only key `BINDLINE_EXPORT_KEY`, of `repo:` followed by this key (A-0001, Change 3); `repo_hid` is not AIDev's `repo_id`."
- **Line 130, Before:** "Exclusions for reasons the eligibility steps do not name are made **before the split is drawn**. Each is listed by name, with its reason, in `eligible_repos.csv`, and reviewed refute-first before the split. For each such exclusion the funnel reports which side of the split the repository would have fallen on."
- **Line 130, After:** "Exclusions for reasons the eligibility steps do not name are made **before the split is drawn**. Each is listed by its `repo_hid` (line 44), with a reason that names no repository, owner or login, in `eligible_repos.csv`, and reviewed refute-first before the split. For each such exclusion the funnel reports, by `repo_hid`, which side of the split the repository would have fallen on."
- **The rank is unchanged (lines 64–68).** The draw still ranks the eligible repositories by the SHA-256 of the AIDev name (line 65), then `:`, then the salt (line 66), and the dev set is still the first ⌊0.3·n⌋. Because the committed list carries no names, the draw runs where the names and the key are, on Jeff's Mac. There each `repo_hid` of the committed list is matched to its name by recomputing the HMAC over the names of the step-0 candidates in the pinned AIDev table; unless every row matches exactly one candidate and no two candidates share a `repo_hid`, the draw does not run.
- **Lines 57 and 69 are unchanged.** Line 57's funnel rows are counts. The split ADR still records the SHA-256 of `eligible_repos.csv` (line 69); that hash also fixes the key, since under any other key every row, and so the hash, would differ.
- **Public reproducibility lost.** With names in the list and the salt public (ADR-0010), anyone could redraw the split from the repository alone and check each row against GitHub and AIDev. A reader without the key can no longer redraw the dev and holdout sets, link a row or a deviation-2 exclusion to its repository, or re-check a row's licence, fork or archived status. Fable's refute-first review of a deviation-2 exclusion reads its `repo_hid` and its reason, not the repository.
- **Audit that remains.** In public: the list is fixed by its SHA-256 in the split ADR before the draw, and n, n_h, the dev count and every funnel row are recomputed from that file alone. On Jeff's Mac, with the key: every `repo_hid` is recomputed from the pinned AIDev table, the one-to-one match with the step-0 candidates is checked, and the split is redrawn from the names and the salt, with the same result each time it is run.
- **Cut-off.** Line 44 is under Data. Change 3 is made before the split is drawn, so it is primary under COMMON §6 and T1 Allowed deviations, item 3.

## What this amendment does not change

- No threshold, value, PROPOSAL, seed, prior, seal, hash, nonce, void condition (beyond void 9's timing words), allowed deviation, blinding rule, role or other date.
- T1's other week wording (line 4 "Scheduled: week 4", line 67 "week-3 M5/M6 work", line 107 "the week-9 check") and T5's "Scheduled: weeks 10–11" (line 4).
- COMMON, T2, T3, T4, T6, T7, ADR-0009 and `vocab/task_class.yaml`, including COMMON §7's week wording for K1, K6, K6a, K6′, K7 and K10.
- T5 item 6, steps 1–4, done before the freeze: the sealed anchor and fallback files and their hashes.
- T1's split salt, the commit of `prereg-v1` (COMMON §6), and its split rule: the name and the rank (lines 64–68), the 30% dev share and the three hashes of the split ADR (line 69).

## Data seen before amending

- **Results: none.** No scored run or check of T1–T7 has run, and `RESULTS.md` does not exist.
- **T1, not seen.** No outcome of any repository, dev or holdout; no pulled PR or review row; no login; no per-repository licence or eligibility flag beyond the names disclosed below; no funnel count; no n, n_h or dev count. The eligibility funnel has not run and the split has not been drawn. `eligible_repos.csv`, the pull's manifest (`data-manifests/github-pull.json`) and the split ADR do not exist.
- **T1, seen.**
  - The step-0 counts and agent mix printed in T1 (lines 40 and 75), measured from the pinned public AIDev table before the freeze. T1 at `prereg-v1`: SHA-256 `9c0558271fdc39465e80a94cb2d52b7e6086b0cab0e496f02e28816d9e000a34`; the pin `data-manifests/aidev.json`: `504ff4166420ab8aeb67c6a33b46dce2996a2b02192ae47e118a18e15a2da12a`.
  - Operational counts of the GitHub pull, which ran and finished on Jeff's Mac (ADR-0013), as recorded in hour notes at `b2b93c9`. In `docs/killlog/hours/wk01/lead-20261020.csv` (SHA-256 `4c6aa2b24be8f10da1e6d6037d0e48b2c1f41fbac77aab7449b68301adbe737b`): line 4 (pull status relayed), line 5 ("licence phase done"), line 6 (the pull finished) and line 9 (all 14,244 pages match their hashes). In `docs/killlog/hours/wk01/PR-11c.csv` (SHA-256 `a263b67edd306d2d99e83ee9764128ab1550e2b197a01e64ea9edaa1ff8fc0a1`): line 2 (the receipt counts of a crashed second run, relayed).
  - The status lines behind these notes were relayed in chat and not committed. The status format prints per-state job counts for the licence phase (todo, running, excluded, gone, failed, passed) and for the PR phase (todo, running, done, gone, failed), then the pages stored, the points used, the mean page cost and an ETA. The build lead may therefore have seen both sets of counts on 2026-10-20, and this amendment counts them as seen. They are the funnel's rows before step 4 (steps 1–3, and the repositories gone or unfetched at the PR pull) and bound n from above; no step-4 or step-5 count exists. Up to twenty repository names with a gone or failed status, from either phase, and the name of the one re-pulled repository, may have been seen; they are public names at step 1 or deviation 1, not outcomes.
- **T5: no data.** The M9 generator, its parameter files and the T5 code do not exist, and there is no simulation output. The build lead has seen none of the sealed texts. The one exposure T5 discloses (Roles and blinding, "Known exposure") is unchanged.

## Primary or secondary

All three changes are made before any scored run of T1 or T5 and before T1's split is drawn, so under COMMON §6 they are primary once `prereg-v1-a1` is signed and pushed. Until then the frozen dates bind. While this file is on `main` without the tag, the runner guard refuses scored runs of T1 and T5 (`prereg/README.md`, Runner guard).
