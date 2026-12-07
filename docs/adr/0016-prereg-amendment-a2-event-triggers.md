# ADR-0016: Pre-registration amendment A-0002: event triggers for the remaining timings

- Status: Accepted
- Date (UTC): 2026-10-21 · Deciders: Jeff (decision relayed 14:00 UTC; approver via the carrying PR's HIGH-STAKES merge Y A-24 and the signed tag `prereg-v1-a2`, pushed 2026-10-21; the tag's values via PR-20, A-25, a delegated merge per D4) · Proposer: build lead (Opus)
- Item / step: M1 · W1-29 · Sources: `prereg/COMMON.md` §5–7, `prereg/README.md` (Amend), A-0001 and ADR-0015, ADR-0006, ADR-0014 and `docs/roadmap.md` (PR #28, head `a5a7a2a`)

## Context

A-0001 replaced two frozen timings (T1's n and the T5 setting) and left the rest of the week wording binding as written; the D5 roadmap asked Jeff whether it needed a further amendment. Its first date is Saturday 2026-10-31, the end of week 2 (K1, the T2 smoke test and pins, the T7 releases, the name hand checks), and K6's burn check falls on Saturday 2026-11-14. On 2026-10-21 at 14:00 UTC Jeff answered, verbatim: "1. yes 2. file a second amendment. no hard dates on this project, the build continious at the pace of engineering". Item 1 confirms his 13:04 UTC YES to A-0001 Change 3, which A-0001 and ADR-0015 record; item 2 is this record.

## Decision

Amendment A-0002 (`prereg/amendments/A-0002-event-triggers-remaining-timings.md`, Tests affected: T1–T7) replaces 35 week-worded phrases in COMMON §7 and T1–T7 with events, each quoted before and after, with its roadmap stage as a cross-reference only. K1 runs when T1's n is counted. K6, K6a and K6′ run when T1 and T3(2), then T1 and T2, then T4's first run are logged. K10's amendment lands before T2's scored run. The smoke test, pins, data card and releases follow their own events, and every Scheduled line names the work it follows. K5's deadline cannot be a build event, because K5 stops the non-gate work that would reach it, so it is a `jeff-approval` hour row that Jeff logs. Dates that fix data, record a decision, name a file or are seeds are kept and listed. T7 keeps 2026-10-25 as its release date and as the earliest day to identify the releases. T5 line 160's freeze date sits in the sealing steps and is left to Jeff. No threshold, value, seed, prior, seal, salt, rule or void condition changes, and no frozen file is edited. Manifest line 12 is appended. The amendment binds once Jeff signs `prereg-v1-a2` on the merge commit, after `prereg-v1-a1`.

## Consequences

- **Tag.** `prereg-v1-a2`, annotated, object `c0f08e5ea9d4e9fb68632ff747412bacb395bb27`, on commit C2 `d499c8e05cf67e2ab787b61bc22499b4c9f4a6ad` (#34's merge), after `prereg-v1-a1`; tag time 2026-10-21T15:57:05Z (tagger the repository owner, epoch 1792598225); `MANIFEST.sha256` at C2 (12 lines) SHA-256 `b8d290254427a3989f3de01793fe210105d10fe1586a22bcbdaed67ee3a4cb5f`, line 12 (A-0002) `1e5be438f69486be17beb8bfa0f9f4ea13dbb82ce756613b30cf29a38a4a8e5b`. Signer `prereg-operator` (Jeff): `git tag -v` with `.github/allowed_signers` gives Good "git" signature, ED25519 key `SHA256:u/ddidYbEtaX9M+VSlkGS3IV0blZ7eKXjSHKzdumpKo` (operator, on GitHub; L, on the box); `prereg_freeze.py verify` state (c), 3 tags, 12 files unchanged (operator; L, on the box at `5b0df28`). A-0002 binds from that push, on the wording as A-0001 amends it.
- Fable's refute-first review is posted on the carrying PR before the merge, as for A-0001, and no tag is signed without it. PR-20 records the tag but, as a D4 merge, changes nothing under `prereg/`, so that text and the Tag column of `prereg/AMENDMENTS.md` wait for a PR under Jeff's own Y.
- PR #28 aligned the roadmap with A-0002 (K5's deadline included) before it merged as `5b0df28`.
- Revisit if Fable finds an event looser than the frozen order, or if Jeff wants K5's deadline tied to a build event.

## Alternatives considered

Jeff ruling the wording to be schedule, with no amendment: he chose an amendment. K5's deadline at stage 11's exit, as the roadmap has it: no deadline arrives while K5 holds. Scheduled lines that only cite the roadmap: a roadmap edit could then move a frozen timing without an amendment.

## Hours estimate 40 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
