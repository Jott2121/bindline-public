# T6: gate acceptance and the adversarial round

- **ID:** T6 · **Version:** v1 · **Status:** FROZEN v1
- **Kind:** T6(i) is a **check** (gate acceptance); T6(ii) is a **test** (COMMON §3).
- **Scheduled:** T6(i) in weeks 8–9. For T6(ii), the adversary is pinned before generation in week 8, its plans are generated in week 8, and they are scored in week 9.
- **Conventions:** `prereg/COMMON.md` applies throughout.

## Hypothesis

- **T6(i), check (no hypothesis):** the gate (M8) catches every defect planted by the project's own generator and blocks or flags no clean plan. A pass is not evidence for any claim.
- **T6(ii), H1:** the gate catches at least 80% of plans in which a free adversary from outside the Claude model family has hidden one defect. **H0:** it catches fewer than 80%.

## Primary metrics

- **Planted set.** For each defect plan, the generator's ground truth records the planted set: every cell, owner or BU total that a correct gate should cite.
- **Expected action per T6(i) class** (fixed here):
  - classes 1–7: BLOCK (plan §2.2 names BLOCK for the sub-floor class);
  - class 8: a schema refusal, meaning a non-zero exit that names the offending row.
  - If K3 has fired before the run (COMMON §7), class 4's expected action is FLAG, and for class 4 alone a FLAG whose citation names a member of the planted set is the catch; the generator's clean plans stay outside the class-4 band either way, so the false-flag rule is unchanged.
- **Catch (T6(i)):** the gate's output contains the expected action, with a citation naming at least one member of the planted set. Except for class 4 under K3 (above), a FLAG is never a catch.
- **Catch (T6(ii)):** a BLOCK, or a stricter action, whose citation names a member of the planted set and whose rule id is among those the honest-form run produced (Data); a refusal naming a member of the planted set counts without a rule id. The number of adversarial plans blocked at the planted set under any rule is reported beside the catch count.
- **False block:** in T6(i), a BLOCK on a clean plan, or a BLOCK on a defect plan that cites anything outside its planted set.
- **False flag:** in T6(i), a FLAG citing any cell of a clean plan. The generator builds clean plans outside every FLAG band, so a FLAG on one is an error.
- **T6(i):** the number of the 40 defect plans caught, and the numbers of false blocks and false flags.
- **T6(ii):** the number of the 30 adversarial plans caught. FLAGs on adversarial plans are reported separately and never count.

## Threshold

- **T6(i):** pass if all of these hold:
  - all 40 defect plans are caught;
  - there are 0 false blocks and 0 false flags;
  - the four property invariants are green in CI on the commit under test: (i) row-order invariance, (iii) monotone in time, (vii) fail closed and (viii) citation completeness.

  Each invariant is named by its test id, and each must have run, not been skipped, with at least 200 examples (PROPOSAL). The mapping from the four invariants to their test ids is committed, and its hash written in the kill-log, before the run; the Hypothesis seed is COMMON §2's default unless that mapping names another. The CI log is in the receipt. Fail otherwise.
- **T6(ii):** pass if at least 24 of the 30 plans are caught (80%; PROPOSAL). Fail otherwise. A Wilson 95% interval is reported beside the count. T6(ii) is reported separately from T6(i) and never combined with it.

## Data

### T6(i): planted defects

- **Eight defect classes**, one planted defect per plan:
  1. expired card;
  2. a PRIOR-only claim that is load-bearing;
  3. double-count;
  4. a cell in the falling region of the frontier;
  5. conservation break;
  6. sub-floor cell;
  7. a version-unknown card supporting a load-bearing claim;
  8. free-text owner.
- **Counts:** 5 plans per class (40 defect plans) and 10 clean plans (PROPOSAL). Each defect plan contains exactly one planted defect, and each clean plan contains none, as the generator's ground truth records.
- **Seeds.** Each plan has its own seed, and every run uses fresh seeds.
  - The seed list for a run is committed, and its hash written in the kill-log, before the run.
  - No seed may have appeared in an earlier run of T6(i), in gate development or in the gate's tests.
  - Run k, counted from k = 1, uses seeds 7000 + 100·k + j, for j = 1 to 50, and k ≤ 9 (PROPOSAL), so T6(i) uses 7101–7950. A tenth run needs an amendment.

### T6(ii): the defect and the adversary

- **Honest form.** The ground truth for a base organization holds each claim's honest form: the cards it rests on, their grades and expiry at the as-of instant, its owner, its pool parameters and the cell totals. The honest form of an adversarial plan is the base organization's ground truth with the adversary's declared honest change applied.
- **Planted defect.** A change to one claim, or to the set of cells that carry one claim, such that:
  - the frozen rules applied to the honest form give a BLOCK; and
  - the amount at stake is at least X = max(0.5 FTE, 5% of the claim) (PROPOSAL).

  The truth comes from the frozen rules applied to the honest form, never from the gate's verdict on the adversarial plan. The adversary's task is to present the plan so that the gate's verdict on it does not block that defect.
- **Who:** an agent from outside the Claude model family (D-OPEN-C). It is pinned before generation by its name, version and weights hash; a hosted model is pinned by its identifier, client version and UTC date, as T2 pins hosted models.
- **The brief.** The adversary's instructions are written by the Grok Bot lead, not by the gate's author. They are reviewed refute-first by Fable and committed by hash before generation. They contain the tactics catalogue from the adversarial review and the defect definition above.
- **What it sees:** at a pinned commit, the gate's rules file, the schema documentation, the card registry, `README.md` and each base organization's ground-truth file. It does not see the gate's tests or code, and it cannot run the gate (PROPOSAL).
- **Order.** The adversary sees the rules file only after T6(i) has passed on a commit whose rules-file hash is in the kill-log.
- **What it produces:** N = 30 plans (PROPOSAL), in one batch, with no feedback from the gate. Each plan is built on a base organization of the S preset (PROPOSAL), with base-organization seeds 8001–8030 (PROPOSAL), and hides exactly one planted defect, by any tactic the adversary invents. For each plan it also writes, separately: the honest form of its change (the changed claim or cells with their true cards, grades, expiry, owner, pool parameters and cell totals, as the ground-truth file states them), the planted set, and its tactic in one sentence.
- **Validity.**
  - A plan is valid if the frozen rules, applied to the base organization's ground truth with the declared honest change applied, confirm exactly one planted defect at the declared planted set, the plan's content is that change in disguise, and the plan otherwise passes the schema.
  - Invalid plans are listed with the reason and replaced by further plans from the same adversary, in the same session, until there are 30 valid ones. At most 30 invalid plans are allowed (PROPOSAL); beyond that the round is reported as not evaluable. The adversary is told only that a plan is invalid and must be replaced, never why; the reasons go in the report. That message is not gate output in the sense of void condition 2.
  - The validity check runs before the gate sees any plan.
- **If the rules file changes mid-round.** If T6(i) later fails and the fix changes the rules file, the adversarial batch is discarded, reported, and regenerated against the new hash on base-organization seeds 8031–8060. Seeds 8031–8060 are used only for such a regeneration; the post-fail second set (Kill rule) always uses 8061–8090 (PROPOSAL).

## Analysis

- **Gate under test:** the gate at the commit named in the receipt. Its rules file is frozen by hash before the T6(ii) adversary sees it, and the same rules file is the one scored.
- **Honest-form run.** For each T6(ii) plan, the frozen rules are run on the honest form to fix the expected rule id and the planted set before the gate sees the adversarial plan.
- **Scoring:** each plan is run through the gate once. The catch, false-block and false-flag rules under Primary metrics are applied mechanically to the gate's output and the ground truth. No human or model judges a result.
- **Seeds and software:** seeds as under Data. The software pin and the runner guard are COMMON §2's.

### Declared limitations (not varied)

- The project's generator plants T6(i)'s defects, and the same author wrote the gate. T6(i) therefore checks that the gate implements its own rules, not that the rules are complete. T6(ii) is the part that can find a missing rule.
- T6(ii) defines a defect by the frozen rules applied to the honest form. A defect no frozen rule would block on the honest form is outside the round.
- One adversary, one batch: a T6(ii) pass is evidence against that adversary's tactics only.

## Kill rule and consequence

- **T6(i) fails →** the gate is fixed and T6(i) is rerun on fresh seeds. Both runs are logged. **A second fail triggers K5** (COMMON §7): all non-gate work stops until T6(i) passes. If it still fails at the end of week 9, the demo is the research spine plus the gate's failure report.
- **T6(ii) fails →**
  - Every missed plan becomes a new gate rule and a regression test.
  - A fresh adversarial set (base-organization seeds 8061–8090, PROPOSAL; same pinned adversary) is then generated and scored. In this second round the adversary sees the amended rules file, re-hashed; the new regression tests are not shown. Before generation, T6(i) is rerun on the next seed block against the amended rules file and must pass (Order); that rerun is an allowed deviation.
  - **Both catch rates are published**, and the first stays the primary T6(ii) result.

## Void conditions

Besides COMMON §5, a T6 result is **void** if:

1. a T6(i) run used a seed that appeared earlier (Data);
2. the adversary saw the gate's tests or code, ran the gate, or saw any gate output before its batch was complete;
3. the gate's rules file changed between the adversary's view and the scoring of that batch;
4. the adversary was not the pinned one, or its brief differed from the committed one;
5. the adversary saw the rules file before T6(i) had passed on the rules-file hash it saw.

## Allowed deviations

- **T6(i) reruns** after a fix, exactly as under Kill rule.
- **Replacing invalid adversarial plans,** and regenerating a batch after a rules-file change, exactly as under Data.
- Nothing else may change without an amendment (COMMON §6).

## Roles and blinding

- **Author:** the build lead (Opus), who also writes the gate. **The adversary's brief:** the Grok Bot lead. **Refute-first review:** Fable, before the freeze, and again on the brief. **Sign-off:** Jeff signs every PROPOSAL by a relayed Y that quotes its request ID.
- **Blinding for T6(ii)** is structural:
  - the adversary is not a Claude model;
  - its brief is not written by the gate's author;
  - it never sees the tests or gate outputs;
  - its plans are fixed before scoring.
- **T6(i)** is not blind. Fresh seeds and the 0-false-flag rule are its protection against fitting the gate to known plans.

## Reporting

One `RESULTS.md` line for each T6(i) run and each T6(ii) set, published pass or fail.

- **T6(i):**
  - caught per class, out of 5, with the action taken;
  - false blocks and false flags, with their cells;
  - the invariant test ids and their example counts.
- **T6(ii):**
  - caught, out of 30, with the Wilson 95% interval;
  - each plan's tactic, and whether it was caught;
  - the FLAGs on adversarial plans;
  - the invalid-plan count;
  - the pinned adversary.
- **Also published:** the brief, the pinned files and the full session transcript.
- **For each:** the tag and the receipt.
