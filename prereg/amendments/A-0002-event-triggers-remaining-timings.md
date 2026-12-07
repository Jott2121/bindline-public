# A-0002: event triggers for the remaining week and date wording

- **ID:** A-0002 · **Amends:** `prereg-v1` (commit `a3f666d6d9bc289fef2a9773a6508538db18b803`, ADR-0010), as amended by A-0001 (`prereg-v1-a1`, to be signed on commit `41eb4c77a72bba17d7ec4e453666a1bea01dd21c`, ADR-0015) · **New tag:** `prereg-v1-a2`
- **Date (UTC):** 2026-10-21
- **Proposer:** the build lead (Opus), on Jeff's decision relayed 2026-10-21 14:00 UTC (08:00 MT), verbatim: "1. yes 2. file a second amendment. no hard dates on this project, the build continious at the pace of engineering". Item 1 confirms his YES of 13:04 UTC (07:04 MT) to A-0001 Change 3; that change is A-0001's, and this amendment does not rule on it. Item 2 answers the question the roadmap (PR #28) left open for Jeff: the dated wording that A-0001 did not replace is amended, here.
- **Refute-first review:** Fable. Fable writes its review outside the repository, and the operator posts it as a comment on the PR that carries this file, before the merge. The review is not part of this file, so this file's hash does not change when it is posted. The operator supplies its text then, and the follow-up PR that records the tag commits it under `prereg/reviews/`. No tag `prereg-v1-a2` is signed without it, and no scored run of T1–T7 starts without it (COMMON §6).
- **Approval:** Jeff's HIGH-STAKES Y on request A-24, relayed as "Y A-24", as the merge approval of the PR that carries this file; Jeff then signs `prereg-v1-a2` on the merge commit on his Mac, after `prereg-v1-a1` is signed and pushed (`prereg/README.md`, Amend).

Tests affected: T1, T2, T3, T4, T5, T6, T7

## Reason

D5 paces the build by stages, not dates (ADR-0014 and `docs/roadmap.md`, PR #28). A-0001 replaced two timings and left the rest of the frozen week wording binding as written; the roadmap asked Jeff whether that wording needed a further amendment. He answered: "file a second amendment. no hard dates on this project". Weeks run Sunday to Saturday from week 1, Sunday 2026-10-18 to Saturday 2026-10-24 (`CONTRIBUTING.md`, Hours). The first remaining date is the end of week 2, Saturday 2026-10-31: K1, the T2 smoke test and pins, the T7 releases and the name hand checks. K6's "End of week 4" is Saturday 2026-11-14, and the wording runs to week 12. Done at other times without an amendment, a rule worded by week could void its test (COMMON §5 item 5). This amendment replaces every remaining week or calendar timing in COMMON, T1–T7, ADR-0009 and `vocab/task_class.yaml` with an event, except T7's release date and T5 line 160 (both below). It changes timing only.

## How the triggers are stated

- Each trigger is an event and stands on its own. The Roadmap column names the stage of `docs/roadmap.md` as proposed in PR #28 (head `a5a7a2a`), as a cross-reference only. If the roadmap's names, numbers or wording change, or it is not merged, the event governs.
- **Logged.** A test, check, run or decision is logged when its outcome is in the kill-log: an ADR or an hour row merged to `main`. A burn check worded "when X is logged" is computed as of the merge that logs X.
- **Order kept.** Each event keeps an item after the work its week put first and that it depends on: a scored run after its smoke test or unsealing record, a burn check after the results it follows, T2 after T1, T5 after the T5 setting, and T4's final run after T5 and T6(ii). T1's Scheduled line also puts T1 after T3(0) and T3(1); that is the roadmap's order (stage 7 after stage 6), not a dependency, since T1 does not use T3's results. Other items that the weeks ordered but that do not depend on each other (for example T4's first run and T6(ii)'s generation) are ordered only by the roadmap's stages, as a cross-reference.
- **Build events.** "The M8 gate core is logged" counts when an ADR or hour row records the gate core as complete. "The M9 generator runs the S and M presets" counts when a run of the M9 generator on both the S and the M preset is logged. "The first pass of the worked example runs the M preset" counts when the worked example's first run on the M preset is logged. Each is logged as defined above.
- **Burn checks.** K6, K6a and K6′ keep their thresholds and ADR-0006's comparison of charged against budgeted Must minutes; only when they run moves. Which items' budgets the comparison covers at an event is the roadmap's "Burn checks" section, outside this amendment.

## Replacements

Each row quotes the frozen words and the words that replace them. The rest of each line is unchanged. Line numbers are those of the files at `prereg-v1`. A-0001 replaces other words of T5 line 4; this amendment replaces only "weeks 10–11." in it.

| File:line | Before | After | Roadmap |
|---|---|---|---|
| `COMMON.md:73` (K1, Trigger) | "End of week 2:" | "When T1's n is counted (T1 line 24, as A-0001 Change 1 words it):" | stage 3 |
| `COMMON.md:77` (K5, Consequence) | "if still failing at the end of week 9," | "if still failing when Jeff logs the K5 deadline (one `jeff-approval` hour row with the UTC time and the words `K5 deadline`, merged to `main` while K5 holds)," | stage 11 exit (see K5 below) |
| `COMMON.md:78` (K6, Trigger) | "End of week 4:" | "When T1 and T3(2) are both logged:" | stage 7 exit |
| `COMMON.md:79` (K6a, Trigger) | "End of week 6:" | "When T1 and T2 are both logged:" | stage 8 exit |
| `COMMON.md:80` (K6′, Trigger) | "End of week 9:" | "When T4's first run is logged:" | stage 11 exit |
| `COMMON.md:81` (K7, Trigger) | "the week-2 hand checks" | "the name hand checks" | stage 15 at the latest |
| `COMMON.md:84` (K10, Trigger) | "The week-2 local-model smoke test fails" | "The local-model smoke test fails" | stage 4 |
| `COMMON.md:84` (K10, Consequence) | "by amendment before week 5" | "by amendment before T2's scored run starts" | before stage 8's scored run |
| `T1-field-backtest.md:4` (Scheduled) | "week 4" | "once T3(0) and T3(1) are logged and the unsealing record (line 81) is merged" | stage 7 |
| `T1-field-backtest.md:67` (Split) | "It is used for week-3 M5/M6 work." | "It is used for the M5/M6 work done before the unsealing record (line 81) is merged." | stages 5 and 6 |
| `T1-field-backtest.md:107` (A1) | "at the week-9 check" | "at the K6′ burn check (COMMON §7)" | stage 11 exit |
| `T2-common-mode.md:4` (Scheduled) | "week 5 (scored run); the local-model smoke test is in week 2" | "the scored run once T1 is logged and the smoke test is logged; the local-model smoke test first" | stage 8; stage 4 |
| `T2-common-mode.md:38` (Development set) | "for the week-2 smoke test" | "for the smoke test" | stage 4 |
| `T2-common-mode.md:50` (CLI checks) | "**CLI checks at the week-2 smoke test.**" | "**CLI checks at the smoke test.**" | stage 4 |
| `T2-common-mode.md:52` (API branch) | "measured at the week-2 smoke test" | "measured at the smoke test" | stage 4 |
| `T2-common-mode.md:55` (two sizes) | "decided at the week-2 pin" | "decided at the pin made at the smoke test" | stage 4 |
| `T2-common-mode.md:83` (Model identifier) | "checked at the week-2 smoke test" | "checked at the smoke test" | stage 4 |
| `T2-common-mode.md:113` (K10) | "the week-2 smoke test runs" | "the smoke test runs" | stage 4 |
| `T2-common-mode.md:115` (K10) | "**before week 5**" | "**before T2's scored run starts**" | before stage 8's scored run |
| `T3-frontier-fidelity.md:5` (Scheduled) | "weeks 3–4" | "T3(0) first (Order of work, step 1); T3(1) once the M5 frontier's code hash is in the kill-log; T3(2) after them" | stage 6; stage 7 |
| `T4-repro-runtime.md:4` (Scheduled) | "week 12 (the M-preset timing is first logged in week 9)" | "the final run once T5 and T6(ii) are logged, before the demo is published (the M-preset timing is first logged once the first pass of the worked example runs the M preset)" | stage 14 (stage 11) |
| `T4-repro-runtime.md:36` (Commands) | "before T4's first logged run in week 9" | "before T4's first logged run" | stage 11 |
| `T4-repro-runtime.md:43` (Required files) | "made before week 9" | "made before T4's first logged run" | stage 11 |
| `T4-repro-runtime.md:57` (Kill rule) | "before the demo is published in week 12" | "before the demo is published" | stage 14 |
| `T4-repro-runtime.md:70` (Allowed deviations) | "before week 12" | "before T4's final run" | stage 14 |
| `T5-break-even-utilization.md:4` (Scheduled) | "weeks 10–11." | "after the T5 setting (A-0001), in the order procedure item 6 sets." | stage 12 |
| `T6-gate-acceptance-and-adversarial.md:5` (Scheduled) | "T6(i) in weeks 8–9. For T6(ii), the adversary is pinned before generation in week 8, its plans are generated in week 8, and they are scored in week 9." | "T6(i) once the M8 gate core is logged and the M9 generator runs the S and M presets. For T6(ii), the adversary is pinned before generation, its plans are generated once the M9 generator runs the S and M presets, and they are scored after that." | stage 10; T6(ii) scored in stage 13 |
| `T6-gate-acceptance-and-adversarial.md:90` (K5) | "If it still fails at the end of week 9," | "If it still fails when Jeff logs the K5 deadline (COMMON §7, as A-0002 words it)," | stage 11 exit (see K5 below) |
| `T7-calibration-check.md:4` (Scheduled) | "the releases are identified in week 2, before any M9 code. The check and its report are in week 9." | "the releases are identified on or after 2026-10-25 (line 33), before any M9 code. The check and its report come once the M9 generator runs the S and M presets." | stage 3; stage 10 |
| `T7-calibration-check.md:33` (Release rule) | "Research identifies them in week 2 and records them" | "Research identifies them on or after 2026-10-25 and records them" | stage 3 |
| `T7-calibration-check.md:33` (Release rule) | "even if they appear before week 9." | "even if they appear before the T7 check." | stage 10 |
| `T7-calibration-check.md:35` (Lists and maps) | "The week-2 data card lists" | "The data card of line 33 lists" | stage 3 |
| `T7-calibration-check.md:54` (Cell floor) | "until the week-9 T7 report" | "until the first T7 report" | stage 10 |
| `T7-calibration-check.md:61` (Minimum size) | "unless the week-2 data card names it" | "unless the data card of line 33 names it" | stage 3 |
| `T7-calibration-check.md:86` (Allowed deviations) | "until the week-9 T7 report" | "until the first T7 report" | stage 10 |

ADR-0009 and `vocab/task_class.yaml` have no week or schedule wording, so no row replaces anything in them.

## K5: a deadline Jeff logs

K5 stops all non-gate work until T6(i) passes. The roadmap puts K5's deadline at stage 11's exit, T4's first logged run. That run needs the first pass of the worked example, which is non-gate work that K5 stops, so while T6(i) fails it never comes, and no other event of the build comes by itself while K5 holds. The deadline is therefore an event Jeff logs: one `jeff-approval` hour row with the UTC time and the words "K5 deadline", merged to `main` while K5 holds. If T6(i) still fails then, the demo is the research spine plus the gate's failure report, as before. It is the one trigger here that is not an event of the build.

## T7: the release date stays

Line 33's "available on 2026-10-25" fixes which releases are used, so it is kept. Week 2 began on that day, Sunday 2026-10-25, so "in week 2" could not identify them earlier. "On or after 2026-10-25" keeps that floor and drops the week's end. The data card already says the releases "cannot be fixed before that date" (`docs/data/data-card.md`, §5).

## Not edited: T5 line 160

T5 line 160 dates the freeze, "Thursday 2026-10-22", within procedure item 6, steps 2–4, which A-0001 lists as done before the freeze. It sits in the sealing steps, so this amendment does not edit it and leaves it to Jeff. The freeze it names is the signed tag `prereg-v1` (ADR-0010).

## Kept, not schedule

These dates and periods fix data, record a decision, name a file or give a seed or value. None times work, so each is unchanged.

- **Format and units.** `COMMON.md:10`: the example instant `2026-10-22T18:00:00Z` shows the format. `COMMON.md:11`: the calendar month is the unit of measurement.
- **Seeds.** `COMMON.md:17` and the lines that use it (`T1-field-backtest.md:94`, `T2-common-mode.md:95`, `T5-break-even-utilization.md:215`): seed `20261022`. `T2-common-mode.md:37`: seed `20261105`. `T2-common-mode.md:38`: seed `20261026`. They are seeds, not dates.
- **T1's data windows.** `T1-field-backtest.md:34` and `:45`–`:47`: months relative to a_r. `:40` and `:47`: the post-window ends by 2025-07, a_r = 2024-12 is excluded, and the AIDev cutoff is 2025-08-01. They define the measurement on the pinned AIDev table. Line 47's "the month before the GitHub pull starts" is fixed by the pull that has run.
- **T7's data.** `T7-calibration-check.md:33`: "available on 2026-10-25" (above). `:34`: retrieval dates, recorded in the manifest. `:42` and `:60`: the 36 most recent published months. `:48`: the simulated horizon H = 12 months.
- **Records of a decision.** "Jeff chose … on" or "(Jeff, …)": `T1-field-backtest.md:46`; `T2-common-mode.md:30` and `:48`; `T3-frontier-fidelity.md:23` and `:59`; `T5-break-even-utilization.md:18`, `:63`, `:96`, `:102`, `:104`, `:128`, `:134`, `:157`, `:160` (its attribution only; its freeze date is above), `:186` and `:273`; `T7-calibration-check.md:22` and `:23`; `docs/adr/0009-version-unknown-caps-at-prior.md:4`, `:9` and `:15`. `T5-break-even-utilization.md:63`'s "the dates of week 5 (item 6)" records a past edit, as A-0001 noted.
- **Recorded facts.** `T2-common-mode.md:49` and `:52`: "the UTC date of the pin" is recorded in the pin. `T6-gate-acceptance-and-adversarial.md:64`: a hosted adversary is pinned by its "UTC date", as T2 pins hosted models. `T3-frontier-fidelity.md:111`: the bot's box "has been the reference machine since 2026-10-18".
- **File names.** `prereg/reviews/fable-2026-10-21.md`: `T1-field-backtest.md:40` and `:135`, `T2-common-mode.md:134`, `T3-frontier-fidelity.md:159`, `T5-break-even-utilization.md:40` and `:65`.
- **Values and rules.** `T3-frontier-fidelity.md:113`–`:114`: 4 and 24 wall-clock hours are compute-branch thresholds. `T2-common-mode.md:82`: the 10-minute time-out. `docs/adr/0009-version-unknown-caps-at-prior.md:23` ("from the first day") and `:28` (a rejected 30-day expiry clock) are the rule's content. `:30` is its hours line.
- **Events, not dates.** "Before the freeze" (for example `T1-field-backtest.md:68`, `:135` and `:137`) names the signed tag `prereg-v1`, an event that has happened.

## What this amendment does not change

- No threshold, value, PROPOSAL, seed, prior, seal, hash, nonce, void condition, allowed deviation, blinding rule, role, kill-rule consequence or "Fed by" entry, and no date under "Kept, not schedule".
- A-0001 and every line it replaces or keys, including T1 line 24, T1 lines 44 and 130, the T5 setting, its start and end, the reveal and its trigger.
- T5 item 6, steps 1–4, and T5 line 160.
- T1's split salt, the commit of `prereg-v1` (COMMON §6), and its split rule: the name and the rank (lines 64–66), the 30% dev share and the three hashes of the split ADR (line 69).
- ADR-0009 and `vocab/task_class.yaml`.

## Data seen before amending

- **Results: none.** No scored run or check of T1–T7 has run, and `RESULTS.md` does not exist.
- **T1.** As A-0001 states under "Data seen before amending", unchanged since. The hashes it gives still hold at `b09b9a9`: T1 at `prereg-v1` `9c0558271fdc39465e80a94cb2d52b7e6086b0cab0e496f02e28816d9e000a34`; `data-manifests/aidev.json` `504ff4166420ab8aeb67c6a33b46dce2996a2b02192ae47e118a18e15a2da12a`; `docs/killlog/hours/wk01/lead-20261020.csv` `4c6aa2b24be8f10da1e6d6037d0e48b2c1f41fbac77aab7449b68301adbe737b`; `docs/killlog/hours/wk01/PR-11c.csv` `a263b67edd306d2d99e83ee9764128ab1550e2b197a01e64ea9edaa1ff8fc0a1`. The eligibility funnel has not run and the split has not been drawn; `eligible_repos.csv`, the pull's manifest and the split ADR do not exist. Since A-0001, PR #27 (`b09b9a9`) added the D3 export code and its tests on synthetic fixtures; the build lead has seen no output of it on pulled data.
- **T2, T3, T4, T6, T7: no data.** At `b09b9a9` the repository holds no lab harness, frontier, simulator, gate, generator or adversary code. No model has been called; the T2 smoke test has not run; no scored item set has been drawn; no simulation or demo has run. No BLS release has been identified or downloaded: `data-manifests/bls.json` does not exist, and the data card (`docs/data/data-card.md`) marks both releases PENDING.
- **T5: no data.** As A-0001 states: no M9 generator, parameter file, T5 code or simulation output exists, and the build lead has seen none of the sealed texts. This amendment was written without opening, quoting or checking any sealed text.

## Primary or secondary

Every change is made before any scored run of T1–T7 and before T1's split is drawn, so under COMMON §6 each is primary once `prereg-v1-a2` is signed and pushed. Until then the frozen wording binds, as A-0001 amends it once `prereg-v1-a1` is signed and pushed. While this file is on `main` without its tag, the runner guard refuses scored runs of T1–T7 (`prereg/README.md`, Runner guard). The manifest under `prereg-v1-a2` lists A-0001's line too, so `prereg-v1-a2` is signed only after `prereg-v1-a1`.
