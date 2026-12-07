# ADR-0008: Blocked-terms scan with keyed digests and a trusted-ref scanner

- Status: Accepted
- 2026-12-07: the key was rotated again and the stage 17 export scan was run by the lead on Jeff's word (#293, ADR-0040).
- Date (UTC): 2026-10-18 · Deciders: Jeff (approver, via the PR-03 merge Y) · Proposer: Engineer
- Item / step: M1 · W1-09a, W1-09b · Sources: plan §1.6, §1.7, §1.9

## Context

An employer identifier in a tracked file, a path, a commit or tag message, a branch name, or a PR title or body must fail CI, and the list itself must not leak. A plaintext or unkeyed-hash list reveals short terms to a dictionary attack. Tripwire's scanner stores unkeyed SHA-256 digests, so its storage is not ported; its exit codes (0, 1, 2) and digest-only output are.

## Decision

`tools/scan_blocked_terms.py` (standard library only) normalises text, hashes every 1–5-token n-gram in a space-joined and a concatenated rendering with HMAC-SHA-256 under `BLOCKED_TERMS_KEY`, and looks the digests up in `tools/blocked_terms.hmac`. `BLOCKED_PATTERNS_EXTRA` regexes are the second stage. CI runs `main`'s copy with `python3 -I -S` on a data-only checkout of the PR head, and both secrets are job-level `env:` on `scan` only. A random canary must give exactly its recorded hit. Exit 2 (fail closed) on a missing or malformed key, a bad digest file, a bad pattern, a canary mismatch, or a tracked file that is unreadable or 5 MB or larger.

## Consequences

- The digest count shows roughly how many terms exist. Misspellings, transliterations, non-Latin scripts and unenrolled glued forms pass (declared misses, §1.9).
- A PR that changes the scanner is scanned by the old one; the new one first runs on the push to `main`.
- Rotation: new key → re-enrol from the offline list → update the Actions and Dependabot secrets → commit the new digest file. Steps: [`../blocked-terms-setup.md`](../blocked-terms-setup.md) (`scan_blocked_terms.py setup --replace`).
- Revisit if a term ever gets past the scan, or when a second human joins.

## Isolation (H-1, decided by Jeff 2026-10-18)

Jeff holds the key and the plaintext list on his own Mac and runs W1-09a there with this scanner. No agent session gets the plaintext, and neither does the bot lead's box. CI uses only three GitHub secrets (`BLOCKED_TERMS_KEY` and `BLOCKED_PATTERNS_EXTRA` for Actions, `BLOCKED_TERMS_KEY` for Dependabot), so the scan runs while Jeff is away; enrolling a new term waits until he is back. This replaces §1.9's operator context on the box. The cloud session that wrote this PR holds neither; its GitHub credential is not the Engineer PAT, so W1-09c does not restrict it (R13).

## Alternatives considered

A plaintext list in a secret (no history, count or tooling); unkeyed SHA-256 as in tripwire (reversible by dictionary); GitHub custom secret-scanning patterns (may need a paid plan, UNVERIFIED).

## Hours estimate 120 · actual pending
