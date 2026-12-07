# ADR-0035: Product direction refreshed after A-0006 and red-team pass 1

- Status: Accepted when the carrying PR merges
- Date (UTC): 2026-12-02 · Proposer: build lead (Opus)
- Deciders: build lead and Fable under D4. The change records decisions already made and changes no rule, test or verdict.
- Item / step: M13 (stage 14, "findings are fixed or listed") · Sources: ADR-0029, `docs/product-direction.md`, A-0006 Changes 1, 2 and 5, ADR-0022, ADR-0024, ADR-0026, `RESULTS.md`, `docs/killlog/red-team-ledger.md` (R-6, R-5, R-8), `docs/gate/red-team-fixes.md` (F-5, R-5), `docs/killlog/status-wk05.md`

## Context

`docs/product-direction.md` binds under ADR-0029, and changes to it go through an ADR. The first red-team pass (R-6) found it stale in four places:
- **A false sentence.** It said the report states, beside each G-04 and G-08 flag, that the capacity model failed. No gate source has that text.
- **"Exits 10 at best."** No shipped rules set carries G-04 or G-08, so this holds only where a rules file adds them.
- **The results table.** It still planned for T2 and T5 results, both cancelled by A-0006, and named "G-01 to G-09".
- **The status line.** It still read "proposed", though ADR-0029 is Accepted.

The enterprise table also still read "built in stage 16" for items already built: the kit (#193 to #195), the audit controls (#196 to #198) and claimed against realized savings (#201, #202).

## Decision

The file is rewritten to state what is true. No check, rule or verdict changes.
- **Frontier checks.** It now says no shipped rules set carries G-04 or G-08, so leaving them out is how the product treats a capacity model that failed T1 and T3. WRITEUP must state those failures (stage 14), since the flags' reasons do not. This corrects ADR-0029's "every product text says so" (that a plan naming pools exits 10 at best): that holds only for a rules file that adds G-04 or G-08.
- **Results.** The table now records how each logged result changed the product, each by the ADR or amendment that decided it. It also names the re-runs R-5 owes at the freeze.
- **Enterprise items.** Each row gains a status column: three are built, and the rest wait for stage 16. Hours are unchanged.
- **Checkpoint ledger.** Row 2's outcome is corrected to match.

## Consequences

- **R-6 closes** when this ADR's PR merges. The ledger row is marked by the next PR that touches the ledger.
- **WRITEUP owes one sentence:** the capacity model failed T1 and T3, so the product sizes on the additive baseline and uses no queue check by default.
- **ADR-0029 stands.** This ADR changes only the plan file under it.

## Alternatives considered

- **Add the "capacity model failed" text to G-04's and G-08's reasons.** Rejected for now.
  - **G-04:** T6's frozen rules carry it, and its reason is written into `blocked_claims.csv`. Changing it would change T6(i)'s outputs between run 1 and the re-run R-5 owes, for no product gain while no shipped rules set carries it.
  - **G-08:** no committed rules file carries it, so the text would reach no user.
  - Either can be added if a deployment wants the checks.

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
