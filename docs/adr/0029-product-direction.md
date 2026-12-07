# ADR-0029: Product direction: an evidence gate for AI-savings claims, adjusted at each result

- Status: Proposed; Accepted when the carrying PR merges on Jeff's own Y
- Date (UTC): 2026-11-13 · Deciders: Jeff (approver, via the carrying PR's merge Y; not a prereg amendment, so no tag) · Proposer: build lead (Opus) · Review: Fable
- Item / step: A2 · W1-40 · Sources: ADR-0019, ADR-0022, ADR-0024, ADR-0026, `prereg/COMMON.md` §7 (K2, K3, K4, K9), T2 (Kill rule), `docs/gate/design.md` (G-04, G-08, G-4), `docs/roadmap.md` (stages 8, 14, 16), `docs/product-direction.md`

## Context

Three results are in, and all three narrow the capacity model: T3(1) failed (K4, validated region empty, ADR-0022), T3(2) failed (buffer void, ADR-0024) and T1 failed (K3, ADR-0026). T2 and T5 are still to run. If T2 fails, or is not evaluable, K2 fires with T1: the gate, the cards and two published nulls ship. If T5 fails, K9 fires: the project becomes an evidence-and-reconciliation gate on additive plans. On 2026-11-13 Jeff set the goal: a genuinely useful open-source product for enterprise, adjusted on the findings as the build goes. The gate already leads (ADR-0019).

## Decision

Bindline is an evidence gate for AI-savings claims in workforce and budget plans: `bindline check` passes, flags or blocks each claim against evidence cards, says which evidence would clear a block, and writes a receipt that hashes every input. Sizing is the additive baseline (K3). The frontier is never the default, but under K3 and K4 as frozen it still drives two FLAG-only checks: G-04 flags pools near or past capacity, and G-08 flags every claim pool, since the validated region is empty. A plan that names pools therefore exits 10 (flags only) at best, and every product text says so. Each logged result gets a product-consequence ADR within one working day of its `RESULTS.md` line (the table in `docs/product-direction.md`). The enterprise items in that plan are planned now (42 h, built in stage 16): the evidence-card kit first, then audit controls, the release basics stage 16 lists, and claimed-against-realized savings (S7). Fable reviews the product as a skeptical FP&A or internal-audit buyer after the K2/K3 decision (stage 8) and before the freeze (stage 14), and Jeff decides whether one real buyer reads it before stage 16.

## Consequences

- No frozen file, amendment or test changes, and the stage order is unchanged. Stage 16 still needs its own ADR with Jeff's Y, which may start from this plan. Back-office task classes still need an amendment (ADR-0019).
- The 42 h and the checkpoint reviews (1.5 h each) are outside the Must budget, as stage 16 is; fixes a checkpoint causes in a Must item (README and write-up in M13, the gate in M8) are charged to that item, so K6′ sees them.
- No spending: paid model use through the adapter needs Jeff's Y. Nothing goes public before stage 17, which only Jeff approves.
- Revisit at each checkpoint, and when K2 or K9 fires.

## Alternatives considered

Lead with capacity sizing: rejected, since T1 and T3 failed and K3 binds. Stop now and publish the nulls: rejected, since the gate's blocks do not rest on the failed tests. Connectors to planning and HR systems: rejected, as in ADR-0019. Plan the enterprise items only at stage 16: rejected, since planning them now lets M8 and M10 keep them cheap.

Note (2026-12-02, ADR-0030 follow-up): A-0006 supersedes this ADR's T2, T5 and M9 assumptions. T2 and T5 are cancelled (Changes 1 and 2), T6(i) runs without M9 (Change 3), and M9 is not built, by Jeff's decision of 2026-11-19 under Change 5; `docs/roadmap.md` reads each stage with A-0006.

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
