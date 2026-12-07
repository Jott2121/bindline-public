# ADR-0001: Jev is excluded from the gate path, permanently

- Status: Accepted
- Date (UTC): 2026-10-18 · Deciders: Jeff (approver, via the PR-05a merge Y) · Proposer: Engineer
- Item / step: A2 · W1-06 · Sources: [O4 §8.1–8.3], [A4 §5.1–5.3, §5.5], [DEC D-44, D-45], [P3 §2.6 rule 4, §8.3]

## Context

Jev (TypeSafe AI) is a hosted "decision model" that returns probabilities and typed answers through an API [O4 §8.1]. Its public sources, all vendor or partner statements checked 2026-10-17, state nothing on determinism, data retention, deprecation or evaluation. They also disagree on host and model name, the GitHub README disclaims being the official site, and a partner post uses a floating `jev-latest` alias [O4 §8.1; A4 §5.1]. All UNVERIFIED. A BINDLINE block must cite rule, card, grade, expiry and receipt hash [P3 §8.3], and the design position rests on the gate having no learned component [P3 §2.6 rule 4].

## Decision

No hosted or learned model is called anywhere in the gate path. Jev, or any similar service, never decides BLOCK, FLAG or PASS, never scores evidence strength and never decides escalation. Grades are provenance facts read by a deterministic validator. Escalation is the rule's severity column, owned by FP&A, HR or legal. Jev is not used for claim extraction either: it returns typed answers, not spans or numbers [A4 §5.2].

## Consequences

- Every verdict stays citable and reproducible; a dated report never depends on a vendor model that may no longer exist.
- A standalone Jev calibration study stays LATER (after 2027-01-15, 10–14 h) and is not a BINDLINE feature [DEC D-45]. Before any key is created, it needs the vendor of record, written retention terms, free-quota terms and the underlying model to be established [A4 §5.4 #5].
- Nothing derived from a real plan, and nothing about the employer, is ever sent to it.
- Revisit: never for the gate path. Any change needs a superseding ADR.

## Alternatives considered

Jev as the evidence scorer or escalation trigger (not citable, not reproducible, moves policy into a vendor model). Jev as a claim extractor (it cannot extract). A shadow-claim detector inside BINDLINE (document parsing is a Won't [P3 §3.5]).

## Hours estimate 10 min · actual pending
