# Product direction: the plan behind ADR-0029

Status: binding since ADR-0029 was Accepted (#167, Y A-85). Changes go through an ADR. ADR-0035 refreshed this file on 2026-12-02, after A-0006 and the first red-team pass (finding R-6).

## What the product is

`bindline check` checks each AI-savings claim in a workforce or budget plan against evidence cards (`docs/gate/design.md`). For every claim it passes, flags or blocks, says which evidence would clear a block, and writes a receipt holding the SHA-256 of the plan and of every card and rules file. It reads plan files only (the M8 Excel template and column mapping) and never connects to a system of record (ADR-0019). Who it is for: FP&A and internal audit first, with HR as co-owner (ADR-0019).

- **Sizing** is the additive baseline (K3, ADR-0026). The frontier is never the default.
- **What the frontier still does.** Under K3 and K4 as frozen, two checks use it, both FLAG only:
  - G-04 flags a pool in, or within 0.05 of, the falling region;
  - G-08 flags every claim pool, because T3(1)'s validated region is empty (ADR-0022).

  **No shipped rules set carries them.** The quickstart's rules leave them out, and so does the production rules folder (`templates/rules/`, `docs/gate/red-team-fixes.md` F-5). T6's frozen rules carry G-04 as a FLAG; no committed rules file carries G-08. A rules file that adds them makes every plan that names pools exit 10 at best.

  **What their reasons say.** G-04's reason names the pool and says it is in, or within the band of, the falling region. G-08's says the pool is outside the region T3 validated. Neither says the capacity model failed T1 and T3, so WRITEUP must say it (stage 14). T5 was cancelled (A-0006 Change 2), so K9 never decides these checks; leaving them out of the shipped rules is how the product treats them.
- **Product text** (README, WRITEUP, the gate report) leads with claims and evidence, not capacity.

## How each result changed the product

Every test now has its `RESULTS.md` line. Each consequence below was decided by the ADR or amendment named.

| Result | Product consequence |
| --- | --- |
| T1 fails (K3) | Sizing is the additive baseline; the frontier is never the default (ADR-0026) |
| T3(1) fails (K4) | The validated region is empty, so G-08 flags every claim pool where a rules file carries it (ADR-0022) |
| T3(2) fails | Sizing through a shock is outside the plan; the README and WRITEUP must say so (ADR-0024, stage 14) |
| T2 cancelled | No concentration check exists or is built. K2's consequence applies by Jeff's decision: the gate, the cards and the published nulls ship, and the worked example stops (A-0006 Change 1) |
| T5 cancelled | The queue framing is not used in product text. K9's consequence applies by Jeff's decision (A-0006 Change 2) |
| T6(i): pass (check) | The gate catches the project's own planted defects, 40 of 40. It is a check, not evidence: classes outside its eight, such as red-team R-1 and R-2, were not tested |
| T4: pass (check) | The quickstart runs in under 10 s with byte-identical outputs |
| T6(ii) and T7 cancelled | No adversarial or calibration claim is made (A-0006 Change 5) |

**Re-runs (red-team R-5).** Gate code changed after T4's final run and T6(i)'s run 1. T6(i) re-ran as run 2 at `33a1ffb` and passed 40 of 40 (ADR-0036, Y A-111). T4 re-ran at the freeze commit `b0e8ba3` and passed (ADR-0037, #265).

## Enterprise items (outside the Must budget)

A buyer who holds no cards gets a block on nearly every load-bearing claim on day one, so the evidence-card kit is the first item, not an extra. Three items were built ahead of stage 16; the rest wait for it.

| Item | Estimate | Status |
| --- | --- | --- |
| Evidence-card kit: a guide, card templates and a worked measurement for one finance-ops and one HR-ops task, so an organization records its own measurements as cards (builds on Should S6; the back-office task classes need an amendment, ADR-0019) | 8 h | design #193, built #194 and #195 |
| Audit controls: who signed each card (a signer and role on the card, `vocab/owner_role.yaml`), an override with a named approver and reason that the report shows, and a one-page guide to checking a receipt's hashes | 6 h | built (#196 to #198) |
| Claimed against realized savings per quarter (Should S7, counted here so the release carries it; its own 2 h stays in the Should total) | 0 h | built (#201, #202) |
| Package and one command: `bindline check` installable from a wheel, offline install from a wheel file, fully offline on macOS; in CI on Linux, possibly through the --deps-online fallback (docs/guide/install.md) (Windows only on Jeff's Y, ADR-0038) | 3 h | stage 16 |
| Pipeline use: the documented exit codes (0, 10, 20, 30) and an example step for the organization's own CI that treats 10 as a pass with flags (docs only; this repository's workflows are not touched) | 1.5 h | stage 16 |
| Model adapter | 4 h | stage 16 |
| Docker image that runs the demo from a clean clone | 2 h | stage 16 |
| Local read-only view of the gate's outputs | 6 h | stage 16 |
| Docs: install, adapter guide, dataset card, how to run, the stated limits | 6 h | stage 16 |
| Sample dataset and data card | 1.5 h | stage 16 |
| Licence, notices and a software bill of materials | 2 h | stage 16 |
| Reserve for what the checkpoints find | 2 h | stage 16 |
| **Total** | **42 h** |  |

Until stage 16, M8 and M10 keep these cheap where it costs nothing now: one entry point, plain-file inputs, and outputs a viewer can read without the code.

## Product checkpoints

After the K2/K3 decision is logged (stage 8), and again before the freeze (stage 14), Fable reviews the README, the demo and one gate report as a skeptical FP&A or internal-audit buyer would. Estimate 1.5 h each. Before stage 16, Jeff decides whether one real FP&A or audit reader sees it; the repository stays private, so that is his call alone. Each finding goes in the ledger below and is either acted on by ADR or answered there.

### Ledger

| # | Checkpoint | Finding | Outcome |
| --- | --- | --- | --- |
| 1 | ADR-0029 review (Fable as buyer, 2026-11-13) | With no cards, nearly every load-bearing claim blocks on day one; the card kit is the product | Kit moved first and raised to 8 h |
| 2 | same | Every pool is flagged by a model that failed three tests, so a pipeline never reaches exit 0 | No shipped rules set carries G-04 or G-08 (ADR-0035); WRITEUP must state the model's failures (stage 14); the CI example is stage 16 work |
| 3 | same | No card signer, no override with sign-off, no receipt guide for an auditor | Audit controls, 6 h |
| 4 | same | Claimed against realized savings is what FP&A wants in year two | S7 carried in the release |
| 5 | same | 24 h buys a demo, not a release candidate; nothing for Windows, offline install or a bill of materials | Re-estimated at 42 h with those items |
| 6 | same | Both checkpoints are the reviewer playing the buyer | Jeff decides on one real reader before stage 16 |
| 7 | Checkpoint 2 (Fable as buyer, 2026-12-03, `main` at `a5e53b2`) | No run shows the gate approving a measured claim: every card is synthetic, and the production rules block all 17 FTE of the quickstart | Stage 16: the sample dataset should show a plan that passes `templates/rules/`; that needs a measured card, and where one comes from under the public-and-synthetic-data rule is the stage-16 ADR's call; not decided by ADR-0038; the sample uses the T6 rules |
| 8 | same | A live card clears the block whatever its measured values are; nothing compares the card's effect with the claim's size | Stated in README and WRITEUP (#258): sizing a claim against its card is the reviewer's job. A check is a stage 16 candidate |
| 9 | same | G-06's reason ("merging the job families ... clears under G-02") reads like permission, not a block | Reworded in #259, before the freeze, so R-5's re-run of T6(i) covers it (T6's frozen rules carry G-06, and its reason is in the CSV) |
| 10 | same | The README put sizing and the T1 chart before the quickstart, with terms undefined | Moved to its own section before "Local loop" (#258) |
| 11 | same | The HTML page lacks each rule's statement, the claim amount, the rules set and the version, so it cannot stand alone as a checklist attachment | Stage 16: the local read-only view. The view shows rule ids and reasons, not rule statements or the rules set |
| 12 | same | Who holds the rules folder, the card folder and the as-of date | WRITEUP's adoption proposal names them (#258); the receipt hashes the rules and cards and records the as-of |
| 13 | same | The quickstart asks for an `oss.pr-review` card on a finance cell | Answered: a demo artefact of the frozen task classes; a deployment declares its own (A-0006 Change 7) |
| 14 | same | The only install route is `uv sync` from a private clone | Stage 16: the wheel and offline install, already planned |
