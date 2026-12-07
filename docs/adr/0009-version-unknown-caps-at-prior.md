# ADR-0009: A version-unknown card caps at PRIOR

- Status: Accepted when PR-08 merges on Jeff's freeze Y. This file is frozen with the pre-registration, so the line is written in its final form now.
- Date (UTC): 2026-10-19 · Deciders: Jeff (approver, via the PR-07a1 merge Y; the decision itself is Q2, 2026-10-18) · Proposer: Engineer
- Item / step: M2 · W1-16 · Sources: [W1 §3.3, §3.4, §8 Q2], [A3 §2 item 6]

## Context

A capacity card records the performer that produced its measurement. Hosted performers are updated silently, so a card whose performer version cannot be named may describe a model that no longer exists [A3 §2 item 6]. Q2 (D-OPEN-B) asked whether such a card should cap at PRIOR or expire on a short clock. Jeff chose the cap on 2026-10-18 [W1 §8 Q2].

## Decision

- If `performer.version_status == "unknown"`, the card's `effective_grade` is PRIOR, whatever grade it declares. The gate reads `effective_grade`, never the declared grade.
- `version` is null exactly when `version_status` is `"unknown"` (rule V-11). A version-unknown card is still schema-valid; only its effective grade is capped.
- What counts as version-known is a **schema rule**, not a review rule (V-11b), so the gate enforces it (refined 2026-10-19 after review finding F-a13; Jeff chose this reading):
  - For a performer of a hosted kind with `version_status` `"known"`, `version` carries the exact model identifier, the client or CLI version and the UTC date of the pin in one string, `<model-id>@<client-version>@<YYYY-MM-DD>`, or the card is invalid. A hosted performer whose version cannot be named in that form has `version_status` `"unknown"` and `version` null (V-11); the card is valid and its effective grade is PRIOR.
  - For a FIELD-OSS card, the performer is the dataset's agent population and `version` is the dataset pin's 40-hex revision. That counts as version-known for shape claims, which are all a FIELD-OSS card may support (V-09).
- The rule is frozen twice, in `prereg/COMMON.md` §4 and in this ADR, and both are listed in the pre-registration manifest; changing either is an amendment.

## Consequences

- LAB cards about hosted agents must name a version in the form above to count above PRIOR. A FIELD-OSS card is version-known through its dataset pin and stays shape-only.
- No expiry clock is needed for version-unknown cards; the cap applies from the first day.
- Property test PS-6 checks that a version-unknown card's effective grade is PRIOR and never above its declared grade.

## Alternatives considered

A short expiry clock (for example 30 days) for version-unknown cards: rejected, because a clock only guesses when a silent change happened, while PRIOR states what is actually known.

## Hours estimate 10 min · the actual stays in the hour log, because this file is frozen
