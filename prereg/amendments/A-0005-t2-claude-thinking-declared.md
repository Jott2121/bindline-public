# A-0005: T2's Claude tiers run at effort `low`, thinking not turned off, declared

- **ID:** A-0005 · **Amends:** `prereg-v1` (commit `a3f666d6d9bc289fef2a9773a6508538db18b803`, ADR-0010), as amended by A-0001 (`prereg-v1-a1`, on commit `41eb4c77a72bba17d7ec4e453666a1bea01dd21c`, ADR-0015), A-0002 (`prereg-v1-a2`, on commit `d499c8e05cf67e2ab787b61bc22499b4c9f4a6ad`, ADR-0016), A-0003 (`prereg-v1-a3`, on commit `13ef05f0b2f0212b1e3957e1fe6492414932ef3f`, ADR-0018) and A-0004 (`prereg-v1-a4`, on commit `71e24cb3130006e6c945bc33d83cdf429cccf272`, ADR-0021) · **New tag:** `prereg-v1-a5`
- **Date (UTC):** 2026-11-11
- **Proposer:** the build lead (Opus), on Jeff's decision Y A-69, given 2026-11-11 23:47 UTC in one message with Y A-66 to Y A-71 (`docs/t2/hosted-cli-design.md`, D-3 (a)). Fable proposed the declaration in its review of #150 (F-7).
- **Refute-first review:** Fable. Fable writes its review outside the repository, and the operator posts it as a comment on the PR that carries this file, before the merge. The review is not part of this file, so this file's hash does not change when it is posted. The follow-up PR that records the tag commits it under `prereg/reviews/`. No tag `prereg-v1-a5` is signed without it, and no Claude tier is called on any T2 item, development or scored, before the tag is pushed (COMMON §6).
- **Approval:** Jeff's HIGH-STAKES Y on request A-72, as the merge approval of the PR that carries this file; Jeff then signs `prereg-v1-a5` on the merge commit on his Mac (`prereg/README.md`, Amend).

Tests affected: T2

## Reason

T2 does not mention thinking. Before the smoke test, the build fixed thinking off for all five models as a model setting (line 56), not a sampling setting (`docs/t2/generator-design.md`, T2G-F7; Jeff, 2026-10-30 00:01 UTC, "Go with your defaults"). With thinking on, both local models ran to the 10-minute time-out on a test-seed item on this build's CPU, so they stay off.

That setting cannot be met for the Claude tiers on the CLI branch:

- The Claude Code CLI has no flag that turns thinking off; it sets thinking depth only through `--effort` (`claude --help`, 2.1.322, read 2026-11-11). Settings and environment variables are not used: the hosted CLI design's allowlist bars thinking variables.
- Claude Opus 5.5 cannot run with thinking off on any interface.

So on the CLI branch the three Claude tiers run at an effort level, at which each model decides whether to think on an item, and the local models do not think. A-0004 does not cover this: it declares a sampling difference whose independent noise biases D_t toward zero, against H1.

Thinking acts through three channels, and their net direction is not known:
- **Shared treatment.** To the extent its effect on which items a model gets wrong is shared by the three tiers, it is correlated within the family and favours H1, as the shared harness does (line 106).
- **Error rates.** It changes the tiers' error rates, and φ depends on them (line 104). Errors near the floor, or a wider spread across the tiers, can lower within-family φ. A tier with no errors has no defined φ (line 89).
- **Noise.** Sampled reasoning is a further independent source in each tier, which lowers Claude-pair φ, as A-0004 Change 3 describes, against H1.

A difference whose direction is not known is declared before the scored run, or the run would carry an undeclared deviation (COMMON §6).

Jeff chose to declare it, with one effort level label for all three tiers: `low`, the closest available setting to the recorded "thinking off" (Y A-69). The same label is not the same treatment on every tier: the tiers' default efforts differ, and effort changes more than thinking depth. The other choices offered were the local models with thinking on too, and thinking off where a tier allows it, which is not uniform and is impossible for Opus.

Nothing else changes. T2 is unchanged since `prereg-v1` (manifest line `ebb11bfd047f5bb41e62f91820d097ce6207d5f4f2644908745e7c9796b472d2`), and its line numbers are those of that file.

## Change 1: a declared limitation (after T2 line 106)

- **Before:** none. Line 106 is the shared-harness limitation, and line 107 is the sampling limitation as A-0004 Change 3 words it.
- **After:** a new bullet after line 106:

  "- On the CLI branch, the three Claude tiers run at effort `low`, the same label for all three, at which each model decides whether to think on an item; the CLI has no flag that turns thinking off, and Claude Opus 5.5 cannot run without it. The local models run with thinking off. To the extent the effect of thinking on which items a model gets wrong is shared by the three tiers, it is correlated within the family and favours H1, as the shared harness does. It also changes the tiers' error rates (line 104) and adds sampled reasoning (line 107, as A-0004 words it), which can lower within-family φ. The net direction is not known, and a pass or a fail is read with that. The pinned list records each model's thinking setting and effort level as run, the receipt records each Claude call's thinking tokens or blocks, and T2's RESULTS line states this limitation beside its verdict."

- **Read as.**
  - The new bullet is cited as "A-0005 Change 1"; it has no line number of its own.
  - The pinned list (line 56) carries the thinking setting and effort level beside each identifier.
  - The effort level is fixed before any Claude tier is called on a development item, and is not changed on development outcomes. The CLI version is the pinned one (H4 of the hosted CLI design) for the whole run; line 54 covers a silent hosted change.
  - If the CLI rejects `--effort low` for a tier, or the stage-4 probe shows it has no effect, no Claude tier is called on a T2 item, and a further amendment is needed.
  - On the API branch, which line 52 keeps, the thinking setting is fixed by a further amendment before any API call. The API can turn thinking off for some tiers and not for Opus 5.5, and no current Claude model accepts `temperature` there (A-0004 Change 2).

## What this amendment does not change

- **Test design:** no test, hypothesis, threshold, existing value, PROPOSAL, seed, item set, adjudicator, exclusion, void condition, allowed deviation, blinding rule, role or date.
- **The CLI branch:** its checks (line 50 as A-0004 words it), the model identifier (line 83), the branch rule of lines 48 to 52, the API branch and its cost rule, the pins (lines 49 and 53 to 56), K10 (lines 113 to 116), and lines 106 and 107 (as A-0004 words them).
- **Local thinking:** the local models' thinking stays off.
- **Other files:** COMMON, T1, T3 to T7, A-0001 to A-0004, ADR-0009 and `vocab/task_class.yaml`.

## Data seen before amending

- **Results.** `RESULTS.md` (SHA-256 `c5a57a04cf728f41a724da18c00c0222f67731b058e38cbc045b8cbbc9c16133`) holds T3(0), T3(1), T3(2) and T1 lines. None is a T2 result, and none bears on thinking.
- **T2 scored data: none.** T2's scored item set has not been drawn, and no model has been called on a scored item.
- **T2 development set (seed `20261026`).** The build lead, this amendment's author, generated it:
  - `data-manifests/t2/dev/41e861c41d63/dev-items.csv`, `56db42add680fab58b7bfb9f20969757a53e0ec22b1f22fecddba216f5ce2626`;
  - `dev-items.jsonl`, `6f937fff2db6ce5276c1b82cbef206e421a4723f804c3847b85f3a71c1291b34`;
  - `generator.json`, `3f8a1b6bfd648e8888abf47ed8c72b9f238b0f8814cb0a8b5fc62e040da04c0a`.
- **T2 local-model runs.** Only the two local models have run, on development item 000 of each family. The author ran each of these and has seen its output:
  - the pre-merge rehearsal `data-manifests/t2/smoke/20261030T002611Z.json`, `3396919266bbaabe6890e2f032f9494457b47a877bfc93278b4ed42414b66fe2`;
  - the formal smoke receipt `data-manifests/t2/smoke/20261102T225618Z.json`, `3e14096182a33688df01cb94556181e5e00f263d75da6c3c85e6176b294a21ae`;
  - the thinking-off check `data-manifests/t2/smoke/20261102T224719Z.thinking.json`, `3480d453cb9a935a7697856a0f421bb7b125399878e2a72838194ec6378a0c35`.
- **The pins.** `data-manifests/t2/local-models.json`, `e5eced7b9ff6dc623ce76135d8608be0a08838f74e6e866e1667b134775eb316`.
- **The thinking-on trial.** The only data that bears on thinking: both local models, with thinking on, ran to the 10-minute time-out on one test-seed `recon.faulted` item (not a development or scored item). It is described in `docs/t2/generator-design.md`, T2G-F7. No receipt of it was committed.
- **Claude tiers: none.** No Claude tier has been called on any item, development or scored, through the CLI or the API. The author read `claude --help` and the CLI reference only. The stage-4 probe (Y A-66), which sends no item, has not run.
- This amendment was written without opening, quoting or checking any sealed text.

## Primary or secondary

The change is made before T2's scored run, so under COMMON §6 it is the primary rule once `prereg-v1-a5` is signed and pushed. Until then T2 reads as `prereg-v1-a4` has it. While this file is on `main` without its tag, the runner guard refuses scored runs of T2 (`prereg/README.md`, Runner guard), and the build calls no Claude tier on a T2 item.
