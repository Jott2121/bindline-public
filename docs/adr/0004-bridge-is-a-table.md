# ADR-0004: The Capacity Bridge is a table, not a waterfall chart

- Status: Accepted
- Date (UTC): 2026-10-18 · Deciders: Jeff (approver, via the PR-05a merge Y) · Proposer: Engineer
- Item / step: M10 · W1-06 · Sources: [A4 §1.4, §4 row 5 #4, §7.3], [O4 §5 #4, §10.3], [DEC D-35], [RM §3.2 M10], [P3 §2.5]

## Context

O4 kept the worked example's Capacity Bridge as a waterfall chart with a "blocked by gate" bar, at no added cost [O4 §5 #4]. A4 showed that O4's own fallback values the chart at 4 h, and that the calendar cannot absorb the v4 additions in weeks 7–11 without un-scoring a test. The only honest source of those hours is the worked example [A4 §1.4]. The table already carries every number [A4 §4]. Jeff locked the cut as an ADR to be written in week 1, so that M10 is planned at 6 h from the start [DEC D-35; A4 §7.3].

## Decision

The Bridge is a table in finance vocabulary: baseline → supported savings → blocked → flagged → commit / stretch / contingency [P3 §2.5]. "Blocked by gate" is a row. There is no waterfall chart. The CFO's visual is the claim-disposition stacked bar (A7), and the P10/P50/P90 band stays in an appendix. M10 is budgeted at 6.0 h (was 10).

## Consequences

- Must drops from 111 h to 107 h before the v4 additions, making 120.5 h in total [RM §3.2].
- Every number in the table must pass `receipts-check`.
- Revisit: a chart could come back only as a Could, after the week-9 burn check, through a new ADR.

## Alternatives considered

The waterfall chart (4 h, unfunded). A Sankey diagram (SKIP: hard to read and unstable across runs [O4 §5]).

## Hours estimate 5 min · actual pending
