# ADR-0002: Demand rebound is a graded demand basis with a FLAG rule

- Status: Accepted
- Date (UTC): 2026-10-18 · Deciders: Jeff (approver, via the PR-05a merge Y) · Proposer: Engineer
- Item / step: A5 (built in M8, week 7) · W1-06 · Sources: [O4 §4.1–4.2], [A4 §3.1–3.4], [DEC D-32], [RM §3.2 A5, §2 rule 7]

## Context

An FTE-reduction claim chains three factors: hours freed per unit of work × units of work demanded ÷ hours per FTE [O4 §4.1]. A card speaks only to the first, so a headcount or backfill-avoidance claim silently asserts flat demand. O4 proposed a `demand_basis` field and a FLAG rule. A4 showed that, as written, any value except one passes unchecked, so it discloses rather than checks [A4 §3.2].

## Decision

The plan file gets a `claim_type` field from a closed list: hours-capacity, FTE reduction, backfill avoidance, cost-only, capability-equivalence. `demand_basis` is required, and its absence is a schema reject (fail closed), only when `claim_type` is FTE reduction or backfill avoidance. The demand basis is a graded registry object like a card. It is FIELD when it is the organisation's own volume history for that work stream, and PRIOR when it is asserted or vendor-supplied. `flat_asserted`, and a rebound scenario with elasticity 0, are PRIOR. Rule R-DEM-01 is a FLAG, never a BLOCK. It fires only on FTE or backfill claims that already pass the evidence checks and whose demand basis is PRIOR, and the report line names both grades. The gate never supplies an elasticity, and no claim that makes no demand assertion carries one.

## Consequences

- The demand assumption becomes visible exactly where it decides the headcount number, without adding noise to rows that are already blocked.
- Artifacts say "demand rebound". A public claim later reversed for quality reasons is a quality-term omission, not rebound, and is never described as rebound [O4 §4.1].
- The pre-registered rebound → reviewer-queue test (e_queue < e_head) stays a Could [DEC D-41].
- Revisit: if T6 shows R-DEM-01 missing evidence-passing FTE claims that assume flat demand.

## Alternatives considered

A rebound number on every claim, or a gate-supplied elasticity (SKIP [DEC D-47]). O4's ungraded three-value field (unfalsifiable). A BLOCK on a PRIOR demand basis (not locked: [DEC D-32] keeps it a FLAG).

## Hours estimate 10 min · actual pending
