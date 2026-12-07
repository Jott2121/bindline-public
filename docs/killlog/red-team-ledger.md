# Self red-team findings ledger

This ledger meets the stage 13 line "the self red-team findings ledger is open" (`docs/roadmap.md`). Stage 14's line "findings are fixed or listed" is read against it, and so is the stage 15 freeze.

## How it works

- **A pass** attacks what the project claims, as a hostile but fair outside reader would: a skeptical FP&A or internal-audit buyer, or a methods reviewer. It reads the texts, runs the demo and probes the gate with hand-made inputs. Each pass records its date, its reviewer and the commit it read.
- **Anyone may add a finding** between passes. Give it the next R number, a date and its source.
- **Every row is closed before stage 14 exits.** That is how stage 14's line "findings are fixed or listed" is read.
- **Severity** says how a row may close:
  - **freeze:** only as "fixed in #N" or "answered". It is the gravest grade.
  - **fix:** only as "fixed in #N" or "answered".
  - **list:** as "listed in WRITEUP", or fixed first.
  - Freeze and fix rows close the same way; what differs in practice is what they hold up: an open fix row blocks stage 14's exit, and a freeze row also blocks the stage 15 freeze ADR, even one stage 14 read as listed with its step still owed.
- **A freeze row that can only close at the freeze commit** (R-5's re-runs) is read this way at stage 14: WRITEUP lists it with the step still owed, and the freeze ADR records it fixed. Stage 15 does not exit until it does.
- **Some fixes need Jeff's own Y.** A fix on the high-stakes list (CONTRIBUTING), such as a changed `RESULTS.md` headline or a re-run of a test, waits for his Y.
- **Status** is one of:
  - **open**;
  - **fixed in #N** (the PR that fixes it);
  - **listed in WRITEUP** (with the section);
  - **answered** (the finding is wrong or already handled; the row says why).
- A row's finding text is not edited after it is logged. A status change names the PR that made it.
- Only a Fable-reviewed PR that gives the reason may change a severity or mark a row "answered".
- The product checkpoints keep their own ledger (`docs/product-direction.md`, "Ledger"). Pass 1 is not the stage 14 product checkpoint. When that checkpoint runs, a finding that belongs to both is logged here and cross-referenced there.

## Pass 1: 2026-12-02, Fable, `main` at `12dab9f`

- **Method:** read-only. The reviewer read the texts, ran the quickstart as `README.md` shows it, and probed the gate with hand-made plans and cards in a scratch folder outside the repository. The build lead re-ran the probes for R-1 and R-2 (both exit 0 with no findings), the commit count for R-5 (9 gate or card commits since T6(i)'s run) and the search for R-3 (no gate module reads `is_synthetic`).
- **Where the source is:** the pass's report and probe files stayed in the session's scratch folder and are not kept. Each row names its evidence in the repository, or describes its probe well enough to repeat it.
- **Rules and as-of:** every probe used the quickstart rules and as-of 2026-12-01 unless the row says otherwise.

| ID | Claim attacked | Finding | Severity | Status |
|---|---|---|---|---|
| R-1 | "the gate checks each claimed saving against current evidence" (`README.md` line 3) | A BU's savings split into claims under 5% each, each citing a card of another task class, run "clean: 0 findings" with exit 0. All 25 FTE show as "Passes, no live LAB or FIELD evidence". `docs/gate/design.md` line 69 allows it. | freeze | fixed in #251 |
| R-2 | "Supported by live evidence" (the key in `blocked_claims.html`) | A claim of 500 FTE on a cell with baseline 20 and headcount 20 is clean, exit 0, and shown as supported. No check bounds a saving by its baseline. | freeze | fixed in #248 |
| R-3 | "No synthetic card is counted toward it or presented as a measurement" (ADR-0034) | The quickstart's headline shows 2 FTE "Supported by live evidence" on C-0001, which is `is_synthetic: true` with an all-zero receipt hash. No gate module reads `is_synthetic`, and no output marks it. The README half, where line 9 says "four example cards" without "synthetic", is already owed under ADR-0034 and stage 14's reading. The open part is the gate output. | freeze | fixed in #249 |
| R-4 | "Only a live LAB or FIELD card supports a claim." (`README.md` line 54) | A hand-written LAB card with a zero receipt hash, signed by the claim owner's own role, cleared both the triage block and the signature flag, and the page shows the claim as "Supported by live evidence". Two defects: the receipt hash is not checked, and the owner may sign. The README never says the gate does not verify measurements. Its fix closes both. | freeze | fixed in #249 |
| R-5 | T4 "pass (check; final run)" and T6(i) "pass" (`RESULTS.md` lines 15 and 17) | T6(i) ran at `0532241` and T4's final run at `45bba14`. Since then 9 commits have changed the gate and card code (8 since T4), so neither result is of the code that ships. | freeze | fixed in #265 |
| R-6 | "The report says, beside each such flag, that the capacity model failed" (`docs/product-direction.md` line 14) | No gate source has that text; G-08's reason says only that the pool is outside the validated region. The file predates A-0006 and is stale elsewhere: "exits 10 at best" (the shipped rules carry no queue checks), live T2 and T5 rows, "G-01 to G-09", status "proposed". | fix | fixed in #254 (ADR-0035) |
| R-7 | "any single malformed input yields exit 30 and no verdict lines" (`docs/gate/design.md` line 87) | The test mapped to it calls `parse_plan` only, with values that all end in "!" (`tests/unit/test_gate_plan.py` lines 120 to 136). It never tests cards, rules, events or the exit code. | fix | fixed in #252 |
| R-8 | T6(i) outcome "pass" (`RESULTS.md` line 15) | T3(0) and T4 read "pass (check)", but T6(i) reads "pass". COMMON section 3 and T6 line 10 call it a check on the project's own planted defects, not evidence. R-1 and R-2 fall outside its eight classes. | fix | fixed in #253 |
| R-9 | "moving `as_of` later never removes a G-01 BLOCK" (`docs/gate/invariants.md` line 8) | The caller picks as-of. With 2026-10-30, the expired-card block and its evidence block both vanish. | list | listed in WRITEUP (Known limits), #255 |
| R-10 | T2 "cancelled (A-0006; neither pass nor fail)" (`RESULTS.md` line 11) | T2 was cancelled after the CLI check H1 failed (roadmap stage 4; the probe of 2026-11-12) and both captures stopped. The frozen text counts a T2 that cannot be evaluated as a fail for K2 (T2 lines 27 and 112). The line and A-0006's Reason do not mention the CLI check. | list | listed in WRITEUP (Known limits), #255 |
| R-11 | "Cells hold head counts only, never a person." (`README.md` lines 47 and 48) | A cell named J.Smith, with headcount 1 and no claim, is accepted. The minimum size blocks only claims; `docs/gate/design.md` line 43 admits it. | list | listed in WRITEUP (Known limits), #255 |
| R-12 | "Stage 8's exit still depends on the cards line" (`docs/killlog/spine-retrospective.md` section 7) | ADR-0034 has since closed stages 4 and 8, so section 7 is stale. | fix | fixed in #246 (a dated pointer to ADR-0034) |

**Claims attacked that held:**
- **The quickstart matches `README.md` lines 22 to 35:** one supported claim, 8 findings, 9 CSV lines, exit 20.
- **T4 reproduces:** the CSV and HTML hashes on Jeff's Mac equal the runner's.
- **T1's numbers in `RESULTS.md` and ADR-0026 match its receipt,** including 100 of 103, 95 of 103, and 6 worse and 2 better.
- **T3(1) and T3(2) match their receipts:** 118 of 192 and 6 of 12.
- **The burn-check arithmetic** in ADR-0027, ADR-0031 and ADR-0033 matches the retrospective and the roadmap.
- **The gate failed closed** on no rules, an empty rules file, a missing `events.csv`, an out-of-range `min_cell` or `load_bearing_share`, and a LAB card past 90 days.

**Not probed:** the override rules (`docs/gate/kit-and-audit.md`, B2) were read but not exercised. The next pass should probe them.
