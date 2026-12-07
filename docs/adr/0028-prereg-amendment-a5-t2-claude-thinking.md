# ADR-0028: Pre-registration amendment A-0005: T2's Claude tiers run at effort `low`, thinking not turned off, declared

- Status: Accepted
- Date (UTC): 2026-11-11 · Deciders: Jeff (decision Y A-69, 2026-11-11 23:47 UTC; approver via the carrying PR's merge Y A-72 and the signed tag) · Proposer: build lead (Opus)
- Item / step: M7 · stage 4 · Sources: `prereg/COMMON.md` §6, `prereg/README.md` (Amend), T2 lines 52, 56, 106–107; A-0004 and ADR-0021; `docs/t2/hosted-cli-design.md` (D-3, #150); `docs/t2/generator-design.md` T2G-F7

## Context

The build fixed thinking off for all five T2 models (T2G-F7). On the CLI branch that cannot hold for the Claude tiers: the CLI has no flag that turns thinking off (`claude --help`, 2.1.322), and Claude Opus 5.5 cannot run without thinking. Fable read the difference as outside A-0004 (review of #150, F-7). Jeff chose to declare it at one effort level, `low` (Y A-69).

## Decision

Amendment A-0005 (`prereg/amendments/A-0005-t2-claude-thinking-declared.md`, Tests affected: T2) adds one declared limitation after T2 line 106: on the CLI branch the three Claude tiers run at effort `low`, at which each model decides whether to think, while the local models stay at thinking off. Its shared part favours H1; its effect on the tiers' error rates and its sampled reasoning can lower within-family φ; the net direction is not known, and a pass or a fail is read with that. The pinned list records each model's thinking setting and effort level, the receipt each Claude call's thinking tokens, and T2's RESULTS line states the limitation. If `--effort low` is rejected or has no effect on a tier, or the API branch is taken, a further amendment is needed first.

No test, threshold, item set, adjudicator, seed or void condition changes, and no frozen file is edited. Manifest line 15 is appended. A-0005 binds once Jeff signs `prereg-v1-a5` on the merge commit and pushes it. No Claude tier is called on any T2 item before then.

## Consequences

- Fable's refute-first review is posted on the carrying PR before the merge. No tag is signed without it.
- **Tag.** `prereg-v1-a5`, annotated, object `16cef8c1d90aa05a12126a3216bc99b1fb6599f9`, on commit `b22379e5ee4b8704afde3423ff1f402a57df9e2a` (#153's merge), after `prereg-v1-a4`; tag time 2026-11-12T23:00:22Z (tagger the repository owner, epoch 1794524422); `MANIFEST.sha256` there (15 lines) SHA-256 `19946461e05b09e0ffd0b261201523a4322b23efb83e65c276b9370fd327ee19`. Fable's review is `prereg/reviews/fable-2026-11-12-a0005.md`.
- `data-manifests/t2/local-models.json` "thinking" is updated, and the pinned list's `claude_tiers` block records `effort: low`, in the CLI-check PR after the tag.
- No money is spent; this changes no branch.
- Revisit if the CLI gains a way to turn thinking off before the scored run.

## Alternatives considered

Local models with thinking on: they ran to the 10-minute time-out (T2G-F7). Thinking off where a tier allows it: not uniform, and impossible for Opus 5.5.

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
