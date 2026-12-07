# ADR-0003: No learned component in the gate

- Status: Accepted
- Date (UTC): 2026-10-18 · Deciders: Jeff (approver, via the PR-05a merge Y) · Proposer: Engineer
- Item / step: A2 · W1-06 · Sources: [P3 §2.3, §2.6 rule 4, §8.3, §5 T4], [O4 §6.6, §8.2], [A4 §5.2]

## Context

BINDLINE's credibility rests on blocks that cite rule, card, grade, expiry and receipt hash [P3 §8.3], and on byte-identical reruns from a seed [P3 §5 T4]. Grades are provenance facts: where, how, and under which sampling-protocol hash a card was measured [P3 §2.3]. The design position is that the engine is an optimisation and queueing model with no learned component, and so may fall outside the AI Act's definition of an AI system (Art. 3(1)). That is UNVERIFIED and not legal advice [P3 §2.6 rule 4].

## Decision

The gate path is deterministic code over plain files. It covers plan-file parsing, rule evaluation, checks 1–8, R-DEM-01 and report generation. It uses no trained or hosted model, no learned threshold and no network call. Every verdict follows from a rule, a card, a grade and an expiry. A learned or LLM-assisted helper may exist only outside the gate. For example, the LATER `draft` claim extractor writes a CSV that the analyst confirms row by row, and the gate never calls it [O4 §6.6]. Testable: T4 byte-identical reruns, and an import check, proposed for M8, that gate modules load no network or machine-learning library.

## Consequences

- A learned scorer would add noise to a question with a crisp answer; this ADR rules it out.
- The AI-Act point stays a stated, UNVERIFIED design position; the README says so.
- Converting messy plan documents into the schema stays manual, and is named as an adoption limit.
- Revisit: only through a superseding ADR, which would also end the design position above.

## Alternatives considered

A learned evidence scorer (ADR-0001's reasons apply). An LLM extraction step inside the gate (breaks determinism; document parsing is a Won't [P3 §3.5]).

## Hours estimate 10 min · actual pending
