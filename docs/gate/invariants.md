# Gate invariants and their tests (design G-5; T6(i) threshold)

T6(i) passes only if these four property invariants are green in CI on the commit under test, each run (not skipped) with at least 200 examples. This file is the committed mapping from each invariant to its test id; its SHA-256 goes in the kill-log before any T6(i) run (T6 Threshold). The Hypothesis seed is named here, as T6 allows: each test below is pinned with `@seed(1022)`, which overrides the `ci` profile's derandomized seed; COMMON §2's default, 20261022, is not used because T7 reserves seeds of 5000 and above for scored runs and G-5 asks for seeds below 5000. Each test also sets `max_examples=200`; Hypothesis counts passing examples, and a few generated plans may repeat. The statistics also show "invalid" examples: plans Hypothesis cut off because they outgrew its early size cap (five times its simplest plan), never examples that failed or were skipped.

| Invariant | Test id |
|---|---|
| (i) row-order invariance: permuting a plan's rows leaves every output byte-identical (runs into an empty `--out`) | `tests/unit/test_gate_invariants.py::test_gi01_invariant_i_row_order_leaves_every_output_byte_identical` |
| (iii) monotone in time: moving `as_of` later never removes a G-01 BLOCK | `tests/unit/test_gate_invariants.py::test_gi02_invariant_iii_a_g01_block_never_disappears_later` |
| (vii) fail closed: one malformed value refuses the whole plan and names its line | `tests/unit/test_gate_plan.py::test_gp06_invariant_vii_one_bad_value_refuses_the_whole_plan` |
| (viii) citation completeness: every output line has a rule id, a citation, and a card with grade and expiry or a cited cell | `tests/unit/test_gate_invariants.py::test_gi03_invariant_viii_every_line_cites_its_rule_and_a_card_or_a_cell` |
| (i), with reviewer pools: the same, on plans that carry pools, under G-04, G-08 and G-06 on the frozen frontier (gate step 6b) | `tests/unit/test_gate_invariants.py::test_gi04_invariant_i_holds_with_reviewer_pools` |
| (viii), with reviewer pools: the same, including G-04, G-08, G-06's G-04 half and the unchecked-pool line, whose cell parts are `*` (gate step 6b) | `tests/unit/test_gate_invariants.py::test_gi05_invariant_viii_holds_with_reviewer_pools` |

The example counts are printed by CI's step "Gate invariants: example counts (T6)", so the CI log, which T6 puts in its receipt, carries them; `receipt.json` from `bindline check` does not. Locally: `HYPOTHESIS_PROFILE=ci uv run pytest --no-cov tests/unit/test_gate_invariants.py tests/unit/test_gate_plan.py --hypothesis-show-statistics`.
