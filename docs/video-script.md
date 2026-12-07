# Video script: Bindline in three minutes

A screen recording of about 3 minutes. The narrator runs the quickstart and reads the outputs as they print. The viewer is a skeptical FP&A or internal-audit lead, or a hiring reviewer, who has not read the repository. Roadmap stage 15 requires this script.

Every figure on screen comes from a run of `main` at `2805c39`, with `--as-of 2026-12-01T00:00:00Z`. Record the run again before filming, and change a figure here if it differs. Film scene 7 only after the R-5 re-runs of T6(i) and T4 (`WRITEUP.md`, "Known limits"), and correct "forty of forty" if `RESULTS.md` changes.

Narration is 448 words. The scene times add up to 3:12, about 140 words a minute overall; the pace varies by scene.

## Scenes

### 1. The problem (0:00 to 0:20)

On screen: the first lines of `README.md`, then the plan file `examples/quickstart/plan.csv` in a spreadsheet view.

Narration:

> A workforce plan says AI will save time. Often the plan books that saving before anyone has measured it. Bindline checks each claimed saving against evidence before the plan goes in. It is for finance and audit. It reads head counts by cell, never a person.

### 2. The one command and its exit code (0:20 to 0:42)

On screen: the terminal.

```sh
uv run bindline check examples/quickstart/plan.csv --cards examples/quickstart/cards \
  --rules examples/quickstart/rules --as-of 2026-12-01T00:00:00Z --out out
echo $?
```

The terminal prints `blocked: 8 findings; 1 claim (2 FTE) is supported only by synthetic cards; outputs in out`, then `20`.

Narration:

> One command. It takes the plan, four example evidence cards, a rules folder and a date. It prints one line: blocked, eight findings. The exit code is twenty. That means at least one block. Zero means clean. Ten means flagged only. Thirty means the run was refused.

### 3. The HTML headline (0:42 to 1:03)

On screen: `out/blocked_claims.html`, the table "Claimed savings by quarter, BU and owner": claimed 17, blocked 13, flagged 2, supported by live evidence 0, supported only by synthetic cards 2.

Narration:

> The plan claims seventeen full-time equivalents. Thirteen are blocked. Two are flagged. Two are supported, but only by synthetic cards. Every card in this demo is synthetic. No claim here rests on a measured one.

### 4. One block and what clears it (1:03 to 1:25)

On screen: the first block in "Blocked: what would clear each block", rule `R-EVID-01`: FIN-OPS/EU/pr-review/engineer 2027-Q1, "load-bearing claim; best live grade FIELD-OSS", to clear "attach a live LAB or FIELD card of task class oss.pr-review". Then the same line in `out/blocked_claims.csv`, showing card `C-0002`, grade and expiry.

Narration:

> Take one block. A claim of two FTE cites a card graded field-OSS. That grade shows shape, not level. The rule needs a live lab or field card. The page says what would clear the block. It names the rule, card, grade and expiry.

### 5. The receipt (1:25 to 1:38)

On screen: `out/receipt.json`, scrolling past `inputs`, `outputs`, `run_id` and `synthetic_cards`. Then `docs/kit/receipt-check.md`: the plan is hashed in canonical form, so its hash is not the hash of the file as saved.

Narration:

> The receipt hashes the plan, every card, the rules and every output. It lists the four synthetic cards. An auditor can check the hashes.

### 6. The production rules folder (1:38 to 2:12)

On screen: `templates/rules/rules.toml`, rule `R-UNEV-01`. Then the terminal, with the plan `templates/rules/fixtures/unevidenced-fail.csv`, run twice, first with `examples/quickstart/rules` and then with `templates/rules`, cards from `examples/quickstart/cards`.

The first run prints `flagged: 3 findings; 1 claim (3 FTE) is supported only by synthetic cards`, exit 10. The three findings are all `R-SIG-01`: card C-0003 is not signed. The second prints `blocked: 5 findings`, exit 20. List the five on screen: one `R-UNEV-01` (G-11: "unevidenced claims are 0.36 of the BU line (10.8%), above the cap of 10%"), three `R-SIG-01` (C-0003 is not signed) and one `R-SYN-01` (the 3 FTE claim's live support is synthetic only). `blocked_claims.csv` has eight lines for them, because it writes one line per cited row.

Narration:

> Now the rules folder meant for production. This test plan has three small claims of 0.12 FTE each, beside one large one. None of the small ones needs a card on its own. Together they are just under eleven percent of the business unit's line. The cap is ten. The example rules only flag the plan, for an unsigned card. The production rules block it on five findings. One is G-11: it catches claims sliced thin.

### 7. What was tested, including the failures (2:12 to 2:38)

On screen: the chart `docs/img/t1-delta-mae.svg`, then the table in `WRITEUP.md`, "What was tested and what happened".

Narration:

> A capacity model was meant to size savings. It did not beat a plain additive baseline on real open-source data. Its error was higher on both measures, though for merges the interval includes zero. Two more tests of the model failed too. Three checks passed: one against textbook queueing formulas, a speed check, and forty of forty planted defects caught. Those are checks, not evidence. None of them shows the gate works on real plans.

### 8. The limits (2:38 to 2:55)

On screen: the para that starts "The gate checks a card's form" in `docs/guide/concepts.md`, then "Known limits" in `WRITEUP.md`.

Narration:

> The limits. The gate checks a card's form, not the measurement behind it. A live lab or field card of the right task class clears the evidence block, whatever its numbers are. Sizing a claim against its card is the reviewer's job. Sizing through a shock is out of scope. The caller chooses the as-of date.

### 9. How to try it (2:55 to 3:12)

On screen: `docs/kit/README.md`, then `examples/kit`.

Narration:

> To try it on your own pilot, use the kit. It has a protocol template, a trial log, and a command that writes the card. Copy the production rules folder and map your work streams. Bindline is private and pre-release. Nothing here has been piloted.

## Timing note

The scene times add up to 3:12. If the recording must stay under 3:00, trim the pauses in scenes 2 to 5.

## Sources

Every number and claim above comes from one of these files or from the gate's own output when run as shown.

- Exit codes 0, 10, 20 and 30, and "refused": `docs/product-direction.md` (the enterprise items table, "Pipeline use"); exit 20 for the quickstart: `WRITEUP.md`, "Reproduce". Exit codes are also in `docs/gate/design.md`, G-4 ("Exit codes"), and `README.md`, "What you get".
- One line of eight findings, 17 claimed, 13 blocked, 2 flagged, 2 supported only by synthetic cards, the four synthetic cards, `R-EVID-01`, `C-0002` and FIELD-OSS: the output of the quickstart run, `out/blocked_claims.html`, `out/blocked_claims.csv` and `out/receipt.json`; the eight findings and the synthetic-only claim also in `docs/guide/quickstart.md`, "The eight claims".
- Every committed card is synthetic: `WRITEUP.md`, "Cards".
- FIELD-OSS shows shape, not level: `docs/guide/concepts.md`, "Evidence grades".
- The receipt hashes inputs and outputs: `README.md`, "What you get"; internal audit checks the hashes: `WRITEUP.md`, "How an organization would adopt it".
- 0.12 FTE claims, 0.36, 10.8 percent and the cap of 10 percent: the output of the G-11 run on `templates/rules/fixtures/unevidenced-fail.csv`; the rule `R-UNEV-01` in `templates/rules/rules.toml`; G-11 and its purpose: `docs/gate/design.md`. The example rules carry no G-11 or G-12 and the production folder does: `WRITEUP.md`, "Cards"; `docs/guide/concepts.md`, "Terms". The five findings and the three flags: the output of the two G-11 runs. 0.36 of 3.36 is 10.7 percent; the gate rounds up to 10.8, so the script says "just under eleven percent".
- The capacity model's error was higher than the additive baseline's on both measures, and the merges interval includes zero: `README.md`, "Why sizing uses the additive baseline"; `RESULTS.md`, T1 row.
- T3(1) and T3(2) failed: `RESULTS.md`; `WRITEUP.md`, "What was tested and what happened".
- Three checks passed (T3(0), T4, T6(i)), 40 of 40 planted defects caught, and "checks, not evidence": `RESULTS.md`, T3(0), T6(i) and T4 rows; `WRITEUP.md`, "What was tested and what happened".
- The gate checks form, not measurement; a live LAB or FIELD card of the claim's task class clears the block whatever its values; sizing is the reviewer's job: `docs/guide/concepts.md`, the para that starts "The gate checks a card's form".
- Sizing through a shock is out of scope: `README.md`, "Why sizing uses the additive baseline" (ADR-0024).
- The caller chooses the as-of date: `WRITEUP.md`, "Known limits", R-9.
- The kit: a protocol template, a trial log and the command that writes the card: `README.md`, "How it works"; `docs/kit/README.md`. The canonical-form hash of the plan: `docs/kit/receipt-check.md`.
- Private and pre-release: `README.md`, "Status and provenance"; nothing has been piloted: `WRITEUP.md`, "How an organization would adopt it".
- Reads aggregate cells only, no column for a person: `README.md`, "Built to be trusted".
