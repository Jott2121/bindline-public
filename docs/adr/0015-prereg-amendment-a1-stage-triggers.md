# ADR-0015: Pre-registration amendment A-0001: stage triggers for T1's n and the T5 setting

- Status: Accepted
- Date (UTC): 2026-10-21 · Deciders: Jeff (decision relayed 04:07 UTC; approver via the carrying PR's HIGH-STAKES merge Y A-23 and the signed tag `prereg-v1-a1`, pushed 2026-10-21; the tag's values via PR-20, A-25, a delegated merge per D4) · Proposer: build lead (Opus)
- Item / step: M1 · W1-29 · Sources: `prereg/COMMON.md` §5–7, `prereg/README.md` (Amend), ADR-0010, ADR-0013, ADR-0014 (PR #28), Fable's review of PR #27

## Context

D5 (ADR-0014, proposed on PR #28) paces the build by stages, not dates. Two frozen rules are fixed by calendar: T1 fixes n "at the end of week 2" (Saturday 2026-10-31), and T5 dates its setting to week 5 (2026-11-15 to 2026-11-21) and words ten more timing phrases by week 5. ADR-0014 left open whether an amendment is needed. On 2026-10-21 at 04:07 UTC Jeff decided, verbatim: "Amend the frozen dates now (narrow), strip usernames from the export". This record covers the first clause; the export is PR-14's. On the same day Jeff said YES to Fable's PR #27 question (Needs Jeff 1, option (b)): T1's eligibility is keyed by an HMAC repository id in this amendment, under its own export-only key, not the pull key `BINDLINE_PULL_KEY`.

## Decision

Amendment A-0001 (`prereg/amendments/A-0001-stage-triggers-t1-t5.md`, Tests affected: T1, T5) replaces those timings with event triggers, each naming its roadmap stage as a cross-reference only. T1's n is the count of eligible rows of `eligible_repos.csv` when the eligibility funnel is complete, fixed by the split ADR's hash of that file before the split is drawn (stage 3). The T5 setting runs from Jeff's start (not before the tag is signed and pushed; logged by a `jeff-approval` hour row merged to `main` before step 5) to the merge of the step-9 ADR. That ADR lands before any M9 code, parameter file or simulation output reaches `main` (beside stages 8–9, before stage 10). The reveal stays triggered by the T5 code hash in the kill-log (T5 lines 5, 72, 129, 175, 243 and 271), so the frozen order holds. Change 3: `eligible_repos.csv` and every other committed funnel or split file name a repository only by `repo_hid`, the HMAC-SHA-256 of `repo:<owner/name>` under `BINDLINE_EXPORT_KEY` (never committed, never leaves Jeff's Mac); the split still ranks by name and salt, on the Mac. No threshold, value, seed, prior, seal, void condition or other date changes, and no frozen file is edited. Its manifest line is appended, its row is in `prereg/AMENDMENTS.md`, and it binds as the primary rule once Jeff signs `prereg-v1-a1` on the merge commit and pushes it.

## Consequences

- **Tag.** `prereg-v1-a1`, annotated, object `53164059f7fc75c97413ec061c331eb3acda2653`, on commit C1 `41eb4c77a72bba17d7ec4e453666a1bea01dd21c` (#33's merge); tag time 2026-10-21T14:54:46Z (tagger the repository owner, epoch 1792594486); `MANIFEST.sha256` at C1 (11 lines) SHA-256 `dfe31eac1c26250e3f91998d978b45f94ea184870d55bd201940f68bdf92fbc9`, line 11 (A-0001) `5e1ae868eb198e9ae7b322df7a3f257e677279489bca0b571067c0a8328457ac`. Signer `prereg-operator` (Jeff): `git tag -v` with `.github/allowed_signers` gives Good "git" signature, ED25519 key `SHA256:u/ddidYbEtaX9M+VSlkGS3IV0blZ7eKXjSHKzdumpKo` (operator, on GitHub; L, on the box); `prereg_freeze.py verify` state (c), 2 tags (operator, after the push). A-0001 binds as the primary rule from that push; before it, the frozen dates bound.
- Fable's refute-first review is posted by the operator as a comment on this PR before merge; Fable writes it outside the repository. The operator supplies its text for the follow-up PR that records the tag, which commits it under `prereg/reviews/`. The tag is not signed without it. PR-20 records the tag but, as a D4 merge, changes nothing under `prereg/`, so that text and the Tag column of `prereg/AMENDMENTS.md` wait for a PR under Jeff's own Y.
- Not amended: COMMON §7's week wording (K1, K6, K6a, K6′, K7, K10), T1's and T5's Scheduled lines, and T2, T3, T4, T6 and T7.
- T1's split salt stays the commit of `prereg-v1`.
- `BINDLINE_EXPORT_KEY` is fixed until T1's `RESULTS.md` line; rotating it changes every `repo_hid`, so a new key is an amendment. Without the key nobody can redraw the split or link a row to a repository; with it, on Jeff's Mac, both are checkable.
- Revisit: if Fable finds a trigger looser than the frozen order.

## Alternatives considered

Jeff's ruling that the dates are schedule: it leaves the void risk arguable, most of all for the T5 rules worded by week 5. Amending all week wording in T1–T7: Jeff asked for a narrow amendment. Keeping names in `eligible_repos.csv` with D3 export-only (PR #27, option (a)), or the id under the pull key: Jeff chose the id under a separate export-only key.

## Hours estimate 45 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
