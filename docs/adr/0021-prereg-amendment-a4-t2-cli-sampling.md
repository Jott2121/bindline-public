# ADR-0021: Pre-registration amendment A-0004: T2's CLI branch runs the Claude tiers at the CLI's own sampling settings, declared

- Status: Accepted
- Date (UTC): 2026-11-02 · Deciders: Jeff (decision relayed 22:21 UTC; approver via the carrying PR's HIGH-STAKES merge Y A-47 and the signed tag `prereg-v1-a4`) · Proposer: a Claude Code build session (not the build lead)
- Item / step: M7 · stage 4 · Sources: `prereg/COMMON.md` §6, `prereg/README.md` (Amend), T2 lines 48–52, 81, 106–107, A-0002, `docs/killlog/status-wk02.md`

## Context

T2 line 50 makes matching the local models' sampling settings a CLI check, and line 81 fails the CLI branch if the hosted interface cannot run at temperature 0 and does not document its settings. The Claude Code CLI has no option that sets temperature or any other sampling setting (`claude --help`, 2.1.316), so the CLI branch fails as written, and line 51 leaves the paid API branch or an amendment. On 2026-11-02 at 22:21 UTC Jeff answered, verbatim: "Amend it".

## Decision

Amendment A-0004 (`prereg/amendments/A-0004-t2-cli-sampling-declared.md`, Tests affected: T2) makes three changes, each quoted before and after. Line 50: matching sampling settings is no longer a CLI check; the system-prompt, tools and model-identifier checks stay. Line 81: the local models run at temperature 0; on the CLI branch the Claude tiers run at the CLI's own settings, recorded in the pinned list as "CLI default, not settable" with `claude --version`; on the API branch the original rule holds. Line 107: the difference is declared; under independent sampling noise it lowers within-family φ at least as much as cross-family φ, so it biases D_t toward zero, against H1, and each Claude tier's run-twice agreement on the development items is reported. No test, threshold, item set, adjudicator, seed or void condition changes, and no frozen file is edited. Manifest line 14 is appended. A-0004 binds once Jeff signs `prereg-v1-a4` on the merge commit and pushes it, before T2's scored run.

## Consequences

- Fable's refute-first review is posted on the carrying PR before the merge, and no tag is signed without it.
- **Tag.** `prereg-v1-a4`, annotated, object `ff34ddc97fa29fee1ad7698a0cb115877b4d3685`, on commit `71e24cb3130006e6c945bc33d83cdf429cccf272` (#110's merge), after `prereg-v1-a3`; tag time 2026-11-06T18:35:26Z (tagger the repository owner, epoch 1793990126); `MANIFEST.sha256` there (14 lines) SHA-256 `e799623c26e82caf84e073db129a0f2604bcd82af29b7691c9b1d2edc764c298`. Verify after the push (build lead): state (c), 5 tags verified, 14 files unchanged. Fable's review is `prereg/reviews/fable-2026-11-06-a0004.md`.
- No money is spent: the API branch stays available only if another CLI check fails.
- The CLI checks that remain (system prompt, tools, model identifier) still run at the smoke test.
- Revisit if the CLI gains a sampling option before the scored run, or if a Claude tier's run-twice agreement shows sampling noise large enough to leave T2 uninformative.

## Alternatives considered

The API branch: meets line 50 as written, at a cost priced from the smoke test's token counts and Jeff's Y. Running the local models at the CLI's settings (line 81's fallback): the CLI does not state them as values a local server can be given.

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
