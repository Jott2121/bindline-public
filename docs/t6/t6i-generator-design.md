# T6(i) defect-plan generator and runner: design

Status: proposed; revised after Fable's round 1 (B-1 to B-3, m-1 to m-9, its answers to Q1–Q4), for its check of the fixes before any code. Sources: `prereg/T6-gate-acceptance-and-adversarial.md` (frozen), A-0006 Changes 3 and 5, `docs/gate/design.md` G-5 to G-8, ADR-0026 (K3 fired). Jeff, 2026-11-19 15:22 UTC: "cancel both" (T6(ii) and T7), so M9 is not built and this generator is the only plan generator.

Nothing here changes `prereg/`. Every PROPOSAL value below is the frozen protocol's own.

## What T6(i) needs, from the frozen file

- **The plans:** 40 defect plans, 5 per class for 8 classes, and 10 clean plans (T6 Data).
- **Each plan:**
  - is built from its own seed;
  - carries one planted defect, or none;
  - has ground truth naming its planted set and its expected action.
- **Expected actions:**
  - classes 1–7 expect BLOCK;
  - class 4 expects FLAG, because K3 has fired (ADR-0026), and a FLAG naming the planted set is then its catch;
  - class 8 expects a refusal: a non-zero exit naming the offending row.
- **A pass needs all three:**
  - all 40 defect plans caught;
  - 0 false blocks;
  - 0 false flags.

  A false flag is any FLAG on a clean plan. A false block is any BLOCK on a clean plan, or a BLOCK on a defect plan that cites something outside its planted set.
- **The invariants:** (i), (iii), (vii) and (viii) are green **in CI** on the commit under test, each run with at least 200 examples, and the CI log is in the receipt. The mapping from invariant to test id is committed and hashed in the kill-log before the run.
- **Seeds:** run k uses 7000 + 100·k + j, for j from 1 to 50. The seed list is committed and hashed in the kill-log before the run.

## Parts

1. **`tools/t6/generate.py`** turns a seed list into one folder per seed, each holding:
   - `plan.csv`;
   - `truth.json`, with the seed, the class (0 for clean), the expected action, and the planted set as cells, BU totals or owner rows.

   The same seed always gives the same plan. Every plan uses one pinned registry and one rules folder (below).
   - **Total:** the generator builds a valid plan for any seed and never refuses one, so a gate miss on a logged seed is a T6(i) miss, never a missing plan.
   - **Independent:** it imports nothing from `bindline.gate` except the plan's column names and the frozen frontier's `region`, which it uses to place pools (Fable, Q4). It never calls a gate check.
   - **Seed to class, fixed:** in the committed seed list, never drawn. Seed j's class is ⌈j/5⌉ for j from 1 to 40, so 5 seeds per class, and clean for j from 41 to 50.
   - **Pinned:** one `as_of`, `2027-01-15T00:00:00Z`, and one quarter, `2027-Q1`, for every plan. Card expiry is read against them.
2. **`tools/t6/registry/`**, the pinned T6 card registry: synthetic cards and `events.csv`.
   - **Live cards:** a live LAB card for each of the five frozen task classes, signed. Each carries `verify_minutes_median`, `verify_minutes_p90` and a `rework_rate` below 1, so the frontier adapter can place its pools (design items 24–25).
   - **Defect cards,** one of each per task class, since `_supporting` filters cards by class: an expired LAB card, a PRIOR-only card and a version-unknown LAB card.

   The registry is fixed; seeds choose structure, never cards. It is hashed in the receipt like any registry.
3. **`tools/t6/rules/`**, the T6(i) rules folder, frozen by hash in the kill-log before the run.
   - **At BLOCK:** G-01, G-02, G-03, G-05 and G-07.
   - **At FLAG:** G-04 (A-0006 Change 3 requires it), G-06 and G-09.
   - **Not included:** G-08 and G-10 (Question 1).
   - **The rest:** `task_classes.toml` maps work streams to the five frozen classes only, with no `[classes]`, `[owner_roles]` or overrides (#191 m-4). `frontier.toml` holds the frozen settings.
4. **`tools/t6/run.py`** first calls COMMON §2's runner guard (`bindline.prereg.guard.require_frozen("T6")`), which exits 3 on any problem, and records the commit SHA and the `uv.lock` hash. It then runs `bindline check` on each plan into its own empty `--out` and scores mechanically.
   - **Catch:** the expected action, with a citation naming a planted-set member.
   - **False block and false flag:** as the frozen file defines them.
   - **Its report:** catches per class out of 5, and the false blocks and flags with their cells.
   - **The invariants are read from CI,** not from a local run: the run cites the CI job on the commit under test, whose step "Gate invariants: example counts (T6)" prints each test's example count, and puts that log in the receipt. Until the account's Actions minutes return on 2026-12-01, no logged T6(i) run can meet the frozen threshold. The logged run therefore waits for that date, or for an amendment, which would need Jeff's Y.
   - **Its receipt:** it hashes every plan, truth file, gate receipt, the seed list and the rules and registry hashes. It is first written, with `"complete": false` and the seeds, before the first plan is gated, so a run that dies still uses its block; it is completed at the end (Fable, #205 B-2). An incomplete receipt is committed, never deleted.
   - **Limits:** it never runs on seeds 7101–7950 without a committed seed list, and it refuses a seed list that repeats any earlier logged run's seeds.
5. **The invariant mapping is the existing `docs/gate/invariants.md`.** It names the six test ids and pins Hypothesis seed 1022. Its SHA-256 goes in the kill-log before the run (Fable, m-3); no new mapping file is added.

## How a plan is built

**The base organization.** It is drawn from the seed:
- 1 to 3 BUs, each with 3 to 8 cells and at least 3 claims in one quarter, so each claim can sit between 5% and 40% of its BU line (Fable, m-8);
- headcount 10 to 60 per cell, so no cell is sub-floor;
- each cell's work stream maps to one of the five classes;
- a `bu_total` row per BU that conserves headcount, baseline and claims exactly.

**Claims.** Each claim:
- cites the live card of its class and saves in its own cell;
- has type `hours-capacity`, so G-09 never applies;
- is between 5% and 40% of its BU line, so each claim is load-bearing and G-02 bites.

**Pools.** Some claim cells, and some cells without a claim, carry `reviewer_pool`, `planned_reviewer_fte` and `agent_volume`.
- **Placement:** the generator places every pool's operating point outside the falling region and more than the 0.05 band from it, with utilization below 0.95, using the frozen frontier's `region` on the pinned registry and settings. G-04 therefore cannot flag a clean plan.
- **One class per pool:** each pool code stays within one task class, since a mixed pool cannot be placed (item 28, exit 30).

**G-06 stability.** All cells of one BU, region, work stream and quarter cite the same live card, so merging them across job families cannot flip G-02. Pools merged under G-8 item 19 are checked against the band too, so G-06's G-04 half does not flip.

**The plants.** Each changes the base organization at one place, and the planted set is exactly what G-3 cites for it.
- **Where:** classes 1, 2, 4 and 7 are planted only on a claim with no job-family sibling claim in its BU, region, work stream and quarter. Otherwise G-06 would flag rows outside the planted set (Fable, m-5).
- **Which card:** each defect card is of the planted claim's own task class (Fable, m-4).
1. **Expired card:** one claim cites the expired card in place of the live one. The planted set is that claim row; G-01 and G-02 both cite it.
2. **PRIOR-only and load-bearing:** one claim cites only the PRIOR card. The planted set is that claim row.
3. **Double count:** a second claim with its own cell is given `saved_in` naming an existing claim's cell of the same task class and BU, so G-02 and G-06 stay silent, with totals kept conserved. The planted set is both claim rows (G-03).
4. **Falling region:** a pool that carries exactly one claim, since G-04 cites every claim on a pool (Fable, m-6), has its volume raised until `region` says falling. The planted set is that claim row (G-04, FLAG under K3).
5. **Conservation break:** one BU total's `claimed_saving` is moved off the cell sum by at least 1. The planted set is that BU total.
6. **Sub-floor cell:** one claim cell's headcount drops below 10, with totals re-conserved. The planted set is the claim row and its cell (G-07).
7. **Version-unknown card:** one claim cites the version-unknown card only. The planted set is that claim row.
8. **Free-text owner:** one claim's `claim_owner` becomes free text, such as `Finance team`. The planted set is that row, by its CSV line. The expected action is exit 30 with a line `REFUSE line N column claim_owner`; a traceback is never a catch.

**Checked by independent predicates.** Each plant is checked by small predicates of its own, written from the frozen definitions and not from the gate's code. These cover expiry against `as_of`, the grade of the cited card, the cell sums, the headcount against 10, the owner against the role list, and the pool's region. A predicate failure is a generator bug, caught by the tests on development seeds and never by a logged run. The generator is total (Part 1), and whether the gate agrees is what the run measures (Fable, B-1, Q4).

## Tests

Development seeds only, below 5000, never 7101–7950 or 8001–8090 (G-6). The tests check:
- **Determinism:** the same seed gives byte-identical plans.
- **Ground truth:** every class's planted set matches the gate's citations, on development seeds.
- **Clean plans:** they pass with exit 0 and no line.
- **The runner's scoring:** run against crafted gate outputs (a catch, a false block, a false flag, a refusal).
- **The seed guard:** it refuses a repeated or forbidden seed list. Its test injects the forbidden range as a parameter and never writes a seed from it (Fable, m-9).
- **Gate agreement:** on development seeds, every defect plan is caught and every clean plan gets no line. This is the generator's own check against the gate, outside any logged run.

## What needs Jeff

- **The logged T6(i) run:** its seed list (run 1 is 7101–7150) and running it. Seeds in that range are off-limits to the lead without Jeff's explicit approval, and the run's result goes into `RESULTS.md`. It cannot meet the threshold before CI runs again on 2026-12-01 (B-2).
- **The rules folder's hash** written in the kill-log before the run, and the run's RESULTS line, both through the usual Y.

## Questions for Fable, and its answers (round 1)

1. **G-08 and G-10.**
   - **G-08:** it flags every claim-carrying pool, because T3(1)'s validated region is empty (ADR-0022). With it in the rules, any clean plan with a claim pool gets a false flag, so the protocol's "every pool included" plus "0 false flags" cannot both hold. Leaving G-08 out of the T6(i) rules folder seems forced. Is that a fair reading, and must it be stated in the run's ADR?
   - **G-10:** product work since #196; the T6 registry's cards are all signed anyway. Is leaving it out right?
2. **Class 3, double count.** It moves one claim's `saved_in` onto another claim's cell, so G-02 also reads the target cell's work stream. Is citing both rows the right planted set?
3. **Class 8, free-text owner.** The gate refuses the whole plan (exit 30) with a line naming the row. Does "a non-zero exit that names the offending row" match that output exactly?
4. **The construction check.** Using the gate's own check functions to verify plants before writing them risks the generator inheriting a gate bug. Is checking plants with independent, simpler predicates better, and the gate's agreement left to the run?

Answers, adopted above:
1. **Leaving G-08 out is fair, though not strictly forced.** Keeping it would mean no claim pools on clean plans, against G-7 step 7. It needs no amendment, since the frozen file fixes no rule list and A-0006 Change 2 calls G-08 optional. It is stated in the run's ADR and RESULTS line, and G-3's G-08 row gains "no T6(i) rules file carries it". Leaving G-10 out is right.
2. **Class 3:** both rows are the planted set, with the target cell of the same task class and BU.
3. **Class 8:** yes. Truth records the CSV line, and a traceback is not a catch.
4. **The construction check:** use independent predicates. The frozen frontier's `region` may still place pools.
