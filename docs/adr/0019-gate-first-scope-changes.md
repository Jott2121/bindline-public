# ADR-0019: Gate first, and scope changes from an outside product review

- Status: Accepted (merged on Jeff's Y A-40)
- Date (UTC): 2026-10-31 · Deciders: Jeff (approver, via the carrying PR's own merge Y A-40, not a delegated merge) · Proposer: build lead (Opus)
- Item / step: M8 · W1-40 · Sources: `docs/roadmap.md` (stages 8–10, "Scope changes, 2026-10-31"), ADR-0014, ADR-0006, `prereg/COMMON.md` §7 (K6a), A-0002, T6, `docs/gate/design.md`

## Context

On 2026-10-31 an outside reviewer looked at the whole product and said: most organizations hold no in-house measurements, so nearly every claim would be blocked; the evidence is mostly coding work while plan savings sit in back-office work; plans live in spreadsheets and planning tools; a cell-level FTE record can read as a layoff calculator; and nothing follows claims to realized savings, while the gate waits on the studies. The lead proposed a plan; Jeff answered "agree, go with your plan" (2026-10-31, request A-40). The index requires an ADR for every scope cut.

## Decision

Gate first: M8 starts after stage 2 and runs beside stages 3–8. Stage 10 waits for stages 8 and 9, so K6a and K2/K3 are decided before any M9 or T6 work, and the rules file is never frozen for the T6(ii) adversary before K3. If K6a fires, M9 drops to S only before any M8 work still left and before stage 10. Must work inside M8's 14 h estimate: the report leads with what evidence would clear each block; an Excel template and a column-mapping file (the plan's XLSX Should, moved into M8); README and write-up positioning as assurance for AI savings claims, for FP&A and internal audit, with HR as co-owner. Shoulds: add S6 (a back-office pilot kit: a measurement protocol and card templates for one finance-ops and one HR-ops task, 2.5 h) and S7 (claimed against realized savings per quarter, 2.0 h); drop S4 (card-impact table and evidence-decay chart, 2.5 h) and S5 (property invariants ii and iv, 2.0 h). The Should total drops by the XLSX item's hours. Back-office task classes wait for an amendment: `vocab/task_class.yaml` is frozen under `prereg-v1` (manifest line 10).

## Consequences

- No frozen file changes. No item's budget of record changes: more charged M8 minutes against the same budget makes K6 and K6′ harder to pass, never easier. If stage 9 exits before stage 7, M8 is on K6's budgeted side.
- T6(i) still runs only once the M8 gate core is logged and the M9 generator runs the S and M presets (A-0002), now also after stage 8.
- Revisit if K6a fires, or if the amendment for back-office task classes is filed.

## Alternatives considered

Keeping the gate after stage 8: it delays the product behind studies it mostly does not depend on. Direct connectors to planning and HR systems: rejected, since a tool that only reads a file passes security review faster (plan §8.2). New lab studies for back-office work now: too costly against the budget; organizations bring their own cards.


Correction (2026-11-03, Jeff at 03:01 UTC, hour row `H-20261103-jeff-06`): the XLSX Should was P3 §3.3 S4 (2 h) and had already gone to LATER under DEC D-36 before RM was written, so RM's 13.0 h Should total does not drop; `docs/roadmap.md` says so.

Note (2026-12-02, ADR-0030 follow-up): A-0006 supersedes this ADR's T2, T5 and M9 assumptions. T2 and T5 are cancelled (Changes 1 and 2), T6(i) runs without M9 and with no stage-8 condition, so "now also after stage 8" no longer holds (Change 3), and M9 is not built, by Jeff's decision of 2026-11-19 under Change 5; `docs/roadmap.md` reads each stage with A-0006.

## Hours estimate 15 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
