# ADR-0034: Stage 4's CLI checks count as run, with H1's failure recorded; stage 8's cards line is cut

- Status: Accepted when the carrying PR merges on Jeff's own Y
- Date (UTC): 2026-12-02 · Proposer: build lead (Opus)
- Deciders: Jeff, as approver via the carrying PR's merge Y. His decision: 2026-12-02 13:47 UTC, verbatim "Yeah". It answered the build lead's question whether to draft one ADR that counts the stage 4 CLI checks as run, with H1's failure recorded, and cuts the stage 8 cards line.
- Item / step: M7 (stages 4 and 8) · Sources: `prereg/T2-common-mode.md` (the CLI branch, lines 48 to 52), A-0004 Change 1, A-0006 Change 1 and "Data seen before amending", ADR-0027, ADR-0030, ADR-0031, ADR-0033, `docs/roadmap.md` stages 4, 8 and 10 to 14 and "How the stages run", `docs/t2/hosted-cli-design.md` "Probe results", `docs/killlog/spine-retrospective.md` section 7, `RESULTS.md` line 11 (T2)

## Context

Two roadmap lines that A-0006 does not remove kept stages 4 and 8 from exiting (ADR-0033; `docs/roadmap.md`, the "Read with A-0006" bullets of stages 4 and 8, from #242). Under the rule in "How the stages run", a line A-0006 does not remove still binds, so each needs a decision.

**Stage 4, "the CLI checks are run".**
- T2's CLI branch (T2 line 50, as A-0004 Change 1 words it) checks that the CLI runs with the committed template as its only system prompt and with tools disabled, and that it reports the model identifier. Sampling is not a CLI check; line 81 governs it. The design split the checks into H1 to H3 (`docs/t2/hosted-cli-design.md`).
- The probe of 2026-11-12, run after ADR-0027 left stage 4 open, evaluated all three. H2 and H3 passed. H1 failed as written: the CLI adds about 585 input tokens the caller did not write, about 565 beyond the framing H1 allows ("Probe results"). Both captures of 2026-11-15 stopped, each with a `stopped` reason in its receipt.
- T2 line 51 gives the consequence of a failed check: the CLI branch is not available, and the scored run waits for the API branch or an amendment. Jeff chose the amendment route: read the added text first, then declare it (Y A-80; the design doc's "Decided after the probe, and the capture"). That was still pending when A-0006 Change 1 cancelled T2, so no scored run waits.
- The other "done when" lines of stage 4 hold. One development item ran end to end on both local models in the smoke runs (`data-manifests/t2/smoke/`), and K10 was decided on 2026-11-02 (`docs/killlog/status-wk03.md`). Those receipts hold the local models' token counts (`prompt_tokens`, `completion_tokens`). No Claude tier's count on a T2 item exists. The counts' only use was pricing the API branch (T2 line 52), which was never taken, so the line holds on the local counts. The draft pin records the two-size branch: one size per family (`data-manifests/t2/local-models.json`, `decisions.two_sizes`). T2 line 56's final pinned list was never committed, since no scored call was made. ADR-0027 left stage 4 open for its CLI checks.

**Stage 8, "at least 4 LAB and FIELD-OSS cards validate with intervals and expiry".**
- A-0006 Change 1 removes T2's cards only ("no T2 card is issued"). T2 was the Must plan's only source of LAB cards; T1's field panel issues no card (RM §3.2, `docs/plan/p3-rm-sections.md`).
- No measured LAB or FIELD-OSS card exists. Every committed card, in `tools/t6/registry/`, `examples/cards/`, `examples/quickstart/cards/` and `examples/kit/`, is synthetic (`is_synthetic: true`).
- The other stage 8 lines hold: T2 is logged as cancelled (`RESULTS.md` line 11); the K2/K3 decision is logged (K3 fired, ADR-0026; K2's consequence applies by Jeff's decision, A-0006 Change 1); the spine retrospective is written (#243); K6a ran (ADR-0031). The T5 setting bullet is moot (Change 2).

## Decision

**1. Stage 4's CLI checks count as run, with H1's failure recorded.** H1 failed, H2 passed, H3 passed, on the probe of 2026-11-12. Under T2 line 51 the CLI branch was not available. Neither the API branch nor the amendment Jeff chose was taken before A-0006 Change 1 cancelled the scored run they served. No further CLI check is run for T2. Stage 4 exits at this ADR's merge.

**2. Stage 8's cards line is cut.** "At least 4 LAB and FIELD-OSS cards validate with intervals and expiry" no longer binds. No synthetic card is counted toward it or presented as a measurement. Stage 8 exits at this ADR's merge, since its entry (stages 2, 4 and 7) and its other lines hold.

**3. The stages that waited on stage 8 exit with it,** as the roadmap's A-0006 reading already states:
- **Stage 10** exits when its entry holds (stage 9 has exited, ADR-0032; stage 8 exits by this ADR).
- **Stages 11 and 12** exit when stage 10 does.
- **Stage 13** has its entry (stage 11). It still owes the self red-team findings ledger, so it has not exited.
- **Stage 14** waits on stage 13.

## Consequences

- **`docs/roadmap.md` changes in four places.** Stages 4 and 8 record these decisions in place of their "Open, for Jeff's decision" sentences. Stage 10's A-0006 reading says that stage 8 exits with this ADR. "How the stages run" says that the cards line, cut here, counts as held, as a line A-0006 removes does. Stage 14's A-0006 reading carries the synthetic-cards sentence (below).
- **`RESULTS.md` is unchanged.** The CLI checks are part of T2's procedure (T2 line 50). T2's line already records the cancellation and lists the probe and capture receipts. No line is added and no headline changes.
- **No burn check reads this.** K6′ was the last (ADR-0033), and M7 already counted from K6a.
- **K2's consequence keeps its wording.** As A-0006 Change 1 applies it, it ships "the gate, the cards and the published nulls". This ADR does not reread "the cards". What the repository ships under it is the card format and validator (stage 2), the evidence-card kit (`docs/kit/`, `examples/kit/`) and the example cards, each marked synthetic. A buyer's own measured cards come from the kit.
- **The spine retrospective is left as written.** It is dated at `e1ac60f`, and its section 7 names these two lines as open for Jeff. This ADR answers them.
- **Product texts** that say no measured card exists stay true. No card's grade or text changes.
- **The demo's LAB clear.** The plan's M13 row asks that one demo claim clear on LAB (RM §3.2). The demo is the gate quickstart (A-0006 Change 4), and its two LAB cards are example cards marked synthetic. Any claim it clears on LAB therefore clears on a synthetic card. `README.md` now says "four example cards" without "synthetic". Stage 14's A-0006 reading now requires the README and WRITEUP to say the cards are synthetic.

## Alternatives considered

- **Keep stage 4 open until H1 passes.** Rejected: H1's only use was T2's scored run, which A-0006 cancelled. Resolving it would mean new CLI calls with no consumer.
- **Record H1 as passed, or as not run.** Rejected: the probe ran it and it failed as written. The decision records that failure.
- **Narrow the cards line to FIELD-OSS cards built from T1's aggregates.** Rejected: that is new work outside the Must plan. The last burn check found the Musts 4.3% over on its sides (K6′, ADR-0033). It would also need a design for which claim such a card clears, and T1 failed (K3). It could be proposed later, outside the Musts, with its own hours.
- **Meet the line with synthetic cards.** Rejected: the line asks for cards that validate with intervals from a measurement. Synthetic cards would misstate what was measured.

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
