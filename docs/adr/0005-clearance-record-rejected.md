# ADR-0005: Clearance record in Jeff's own words: not kept

- Status: Rejected
- Date (UTC): 2026-10-18 · Deciders: Jeff (decided in the build session, 2026-10-18) · Proposer: Engineer
- Item / step: M1 · W1-06 (H-2) · Sources: [P3 §11 #14], [DEC D-14], [RM §0], [W1 §5.2, §8a H-2]

## Context

The plan proposed ADR-0005 as a dated personal clearance record, relayed as the one-way item H-2 [P3 §11 #14; W1 §5.2]. The decisions log already treats the matter as settled [DEC D-14].

## Decision

Jeff decided on 2026-10-18 not to keep a separate clearance statement. The independence statement in `README.md` and `CONTRIBUTING.md` stands as written: the project is built on his own time and equipment from public and synthetic data only, uses no employer data, systems or confidential information, and is not affiliated with or endorsed by any employer.

## Consequences

- H-2 leaves the list of one-way approvals (−5 approval minutes in week 1, see ADR-0006).
- W1-06's "matches the relayed text byte for byte" check does not apply.
- PR-05 no longer waits on the scan for this text. The scan is live anyway since PR-03b.
- The policy check that [A4 §2.2] asks for before the LATER O\*NET mapping refers to [DEC D-14] and the independence statement.
- Revisit: if Jeff wants a dated record later, he writes it, and a new ADR supersedes this one.

## Alternatives considered

A one-sentence dated statement, and the plan's full skeleton. Both declined.

## Hours estimate 5 min · actual pending
