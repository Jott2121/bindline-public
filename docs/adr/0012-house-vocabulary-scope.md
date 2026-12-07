# ADR-0012: House vocabulary applied literally, from one list file

- Status: Accepted
- Date (UTC): 2026-10-18 · Deciders: Jeff (approver, via the PR-04b merge Y) · Proposer: Engineer
- Item / step: M1 · W1-13 · Sources: [RM §2 rule 7], [A4 §2.2, §3.1, §7.2], [A3 §1.1 row 5], [W1 §1.11, §3.4, §8 Q7]

## Context

ROADMAP §2 rule 7 bans four words from every artifact and names the house replacements for two of them, "demand rebound" and "re-solve marginal value" [RM §2 rule 7]. The reviewer proposed a narrower scope: the last two words banned only in the README and public docs [A4 §7.2]. Q7 asked which scope applies, and Jeff chose the literal one on 2026-10-18 [W1 §8 Q7]. A literal ban also covers ADR titles, commit messages and PR descriptions, which is where agents slip [W1 §8 Q7]. A lint needs the words written down somewhere, while Jeff's own rule is never to write them in a tracked file.

## Decision

- **Scope (Q7, literal):** the four entries are banned in every tracked file, code identifiers included [A3 §1.1 row 5], and in tracked paths.
- **One list file:** `vocab/house_banned.yaml` is public and is the only tracked file that spells the entries out (Jeff, 2026-10-18). The lint's tests read it at run time and build their fixtures in temporary repositories.
- **Matching:** case-insensitive and whole-word on raw text, plurals included, a multi-word entry across any run of spaces, newlines or hyphens. There is no camelCase splitting, so an entry glued to other letters (a query-language name, say) is not a hit [W1 §1.11]. Hits print the entry number and the house replacement, never the word.
- **PR text:** in CI on a pull_request event the lint also checks the PR title and description (Jeff, 2026-10-18). Commit messages stay a review duty, because the `vocab` job has no history.
- **Style rule:** datetimes in tracked files under `examples/` and `registry/` must end in `Z` [W1 §3.4].
- `tools/vocab_lint.py` enforces all of this in CI (`vocab`) and as a local pre-commit hook: exit 0 clean, 1 hits, 2 fail closed.

## Consequences

- T2 is written as "model family", and the card schema uses `model_family` [W1 §1.11].
- An identifier that joins an entry to other letters with an underscore passes, since whole-word matching cannot see it. Review catches those.
- Revisit if the lint blocks a necessary proper name, such as a cited paper's title. That needs an ADR, not an ad-hoc exemption.

## Alternatives considered

The narrower README-only scope for the last two words [A4 §7.2]. Hashed entries in the list file, as the blocked-terms scan uses: the list is public, so hashing would only hide it from reviewers.

## Hours estimate 10 min · actual pending
