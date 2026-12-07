# A-0004: T2's CLI branch runs the Claude tiers at the CLI's own sampling settings, declared

- **ID:** A-0004 · **Amends:** `prereg-v1` (commit `a3f666d6d9bc289fef2a9773a6508538db18b803`, ADR-0010), as amended by A-0001 (`prereg-v1-a1`, on commit `41eb4c77a72bba17d7ec4e453666a1bea01dd21c`, ADR-0015), A-0002 (`prereg-v1-a2`, on commit `d499c8e05cf67e2ab787b61bc22499b4c9f4a6ad`, ADR-0016) and A-0003 (`prereg-v1-a3`, on commit `13ef05f0b2f0212b1e3957e1fe6492414932ef3f`, ADR-0018) · **New tag:** `prereg-v1-a4`
- **Date (UTC):** 2026-11-02
- **Proposer:** a Claude Code build session working for Jeff (not the build lead), on Jeff's decision relayed 2026-11-02 22:21 UTC (15:21 MT), verbatim: "Amend it". It answers the question whether T2's CLI sampling check is met by a narrow amendment that declares the difference, at no cost, or by the API branch, priced from the smoke test's token counts (T2 lines 51 and 52). The build lead had named the amendment as its pick when the build paused on 2026-11-01.
- **Refute-first review:** Fable. Fable writes its review outside the repository, and the operator posts it as a comment on the PR that carries this file, before the merge. The review is not part of this file, so this file's hash does not change when it is posted. The follow-up PR that records the tag commits it under `prereg/reviews/`. No tag `prereg-v1-a4` is signed without it, and no scored run of T2 starts without it (COMMON §6).
- **Approval:** Jeff's HIGH-STAKES Y on request A-47, relayed as "Y A-47", as the merge approval of the PR that carries this file; Jeff then signs `prereg-v1-a4` on the merge commit on his Mac (`prereg/README.md`, Amend).

Tests affected: T2

## Reason

T2 line 50 makes "the same sampling settings as the local models" one of the CLI checks, and line 81 says what happens when the hosted interface does not accept temperature 0: every model runs with that interface's documented sampling settings, and if they are not documented, the CLI branch fails its checks. The Claude Code CLI lets the caller set the system prompt, the tools and the model, but it has no option that sets temperature or any other sampling setting (`claude --help`, version 2.1.316, read 2026-11-02), so the Claude tiers cannot be run at temperature 0 through it. Line 81's fallback, running the local models at the CLI's settings, needs those settings stated as values a local server can be given; this amendment does not rest on whether they are. As written, the CLI branch fails its checks at the smoke test, and line 51 leaves two ways on: the API branch, which spends money on Jeff's Y to its cost, or an amendment that declares the difference (COMMON §6). Jeff chose the amendment.

Nothing else changes. Line numbers are those of the files at `prereg-v1-a3`; T2 is unchanged since `prereg-v1` (manifest line `ebb11bfd047f5bb41e62f91820d097ce6207d5f4f2644908745e7c9796b472d2`), and line 50 is quoted as A-0002 words its opening.

## Change 1: the CLI checks (T2 line 50)

- **Before:** "- **CLI checks at the smoke test.** The CLI must run with the committed template as its only system prompt, with tools disabled and with the same sampling settings as the local models, and it must report the model identifier."
- **After:** "- **CLI checks at the smoke test.** The CLI must run with the committed template as its only system prompt and with tools disabled, and it must report the model identifier. Its sampling settings are not a CLI check: line 81, as A-0004 Change 2 words it, governs them."
- **Read as.** Lines 51 and 52 are unchanged: if a remaining check fails, the CLI branch is not available, and the scored run waits for the API branch or for a further amendment.

## Change 2: temperature (T2 line 81)

- **Before:** "- Temperature is 0 for every model. If the hosted interface does not accept it, every model, the local ones included, runs with that interface's documented sampling settings, and they are recorded. If they are not documented, the CLI branch fails its checks (Data)."
- **After:** "- Temperature is 0 for both local models. On the CLI branch, the Claude tiers run with the CLI's own sampling settings, which the CLI does not let the caller set; the local models stay at temperature 0, and the difference is a declared limitation (A-0004 Change 3). The pinned list records each model's sampling settings as run; for each Claude tier on the CLI branch it records "CLI default, not settable", with `claude --version`. On the API branch, temperature is 0 for every model; if the API does not accept it, every model, the local ones included, runs with the API's documented sampling settings, and they are recorded."

## Change 3: the sampling limitation (T2 line 107)

- **Before:** "- All models use the same sampling settings, so sampling noise does not separate the Claude tiers from the local models. If those settings are stochastic, the noise lowers every φ, which works against H1 overall. The development items are run twice per model with the scored settings, and each model's agreement between the two runs is reported."
- **After:** "- On the API branch, all models use the same sampling settings, so sampling noise does not separate the Claude tiers from the local models; if those settings are stochastic, the noise lowers every φ, which works against H1 overall. On the CLI branch, the Claude tiers run at the CLI's own settings and the local models at temperature 0. If the CLI's settings are stochastic, their noise lowers the φ of every pair that includes a Claude tier. Unless the two-size branch runs, every within-family pair is a pair of Claude tiers and every cross-family pair includes at most one, so under independent sampling noise the within-family mean falls at least as much as the cross-family mean, and D_t is biased toward zero, against H1. The development items are run twice per model with the scored settings, and each model's agreement between the two runs is reported; on the CLI branch, a Claude tier whose two runs disagree on any development item shows that its sampling is stochastic, and T2's RESULTS line says so."

## What this amendment does not change

- No test, hypothesis, threshold, value, PROPOSAL, seed, item set, adjudicator, exclusion, void condition, allowed deviation, blinding rule, role or date.
- The CLI's other checks (the committed template as the only system prompt, tools disabled, the model identifier from structured output: lines 50 and 83), the branch rule of lines 48 to 52, the API branch and its cost rule (line 52), the pins (lines 49, 53 to 56), K10 (lines 113 to 116) and line 106's harness limitation.
- COMMON, T1, T3 to T7, A-0001 to A-0003, ADR-0009 and `vocab/task_class.yaml`.

## Data seen before amending

- **Results: none.** No scored run or check of T1 to T7 has run, and `RESULTS.md` does not exist. T2's scored item set has not been drawn, and no model has been called on a scored item.
- **T2 development data.** The development set is committed under `data-manifests/t2/dev/` (seed `20261026`). One pre-merge rehearsal of the local-model smoke runner ran on development item 000 of each family; its receipt is `data-manifests/t2/smoke/20261030T002611Z.json` (SHA-256 `3396919266bbaabe6890e2f032f9494457b47a877bfc93278b4ed42414b66fe2`, `k10_pass` true). It is a rehearsal and decides nothing (`tools/t2/smoke.py`). This amendment's author read the receipt's top-level keys only.
- **Formal stage-4 smoke (after the draft, before this PR).** This amendment was drafted on 2026-11-02 at about 22:21 to 22:30 UTC. The formal local-model smoke ran afterwards in the build lead's session and merged in #96 (PR-67): receipt `data-manifests/t2/smoke/20261102T225618Z.json` (SHA-256 `3e14096182a33688df01cb94556181e5e00f263d75da6c3c85e6176b294a21ae`; its merge title records K10 pass), with the thinking check `data-manifests/t2/smoke/20261102T224719Z.thinking.json` (SHA-256 `3480d453cb9a935a7697856a0f421bb7b125399878e2a72838194ec6378a0c35`), against the pins in `data-manifests/t2/local-models.json` as of #95 (SHA-256 `e5eced7b9ff6dc623ce76135d8608be0a08838f74e6e866e1667b134775eb316`). Only the two local models ran, on development items; no Claude tier was called (`docs/killlog/hours/wk03/PR-66.csv`: "CLI checks wait for A-0004"). The author has not opened either receipt, and nothing in this amendment changed after they were written except its request and ADR numbers.
- **Claude tiers.** The author has sent no item, development or scored, to any Claude tier through the CLI or the API; it read `claude --help` only. The repository records no CLI check run (`docs/killlog/status-wk02.md`, "Open into week 3").
- This amendment was written without opening, quoting or checking any sealed text.

## Primary or secondary

Every change is made before T2's scored run, so under COMMON §6 each is the primary rule once `prereg-v1-a4` is signed and pushed. Until then T2 lines 50, 81 and 107 bind as written, and the CLI branch fails its sampling check at the smoke test. While this file is on `main` without its tag, the runner guard refuses scored runs of T2 (`prereg/README.md`, Runner guard).
