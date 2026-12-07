# Red-team pass 1 fixes: design

This design closes the gate's half of the freeze findings in the self red-team ledger (`docs/killlog/red-team-ledger.md`, pass 1): R-1, R-2, R-3 and R-4. R-5 is not gate code and is planned at the end.

**What changes for everyone, and what is opt-in.**
- **Always on:** F-2's refusals, V-17 and G-10's new trigger. They change verdicts only on inputs pass 1 showed are wrong.
- **Opt-in:** the new checks G-11 and G-12 fire only where a rules file names them. A rules file that names neither gives the same verdicts as before. The production rules folder (F-5) names both. T6(i)'s frozen rules (ADR-0032) are not edited.
- **Words:** the headline, the CLI's closing line, the receipt and `README.md` change in every rules set.

## F-1. Unevidenced claims can add up to a whole BU line (R-1)

- **Finding.** A claim under `load_bearing_share` passes G-02 with no evidence. A BU line split into such claims runs with no findings and exit 0.
- **New check G-11, `evidenced_share`.**
  - **Counted claims:** the claims G-02 lets pass with no evidence. A counted claim has no live supporting card graded LAB or FIELD, and is not load-bearing. A synthetic card counts as support here; G-12 handles synthetic cards. A claim G-02 blocks is load-bearing, so it is not counted.
  - **Fires when:** for a BU line (a BU and quarter, G-2), the counted claims' saving is more than `max_unevidenced_share` of the line.
  - **Parameters:**
    - `max_unevidenced_share`, a float in (0, 1], default 0.10.
    - `load_bearing_share`, as G-02's, default 0.05. A G-11 rule needs a G-02 rule in the same rules folder, and every G-02, G-06 and G-11 rule there must carry one value, or the rules folder is refused (G-8 item 10; added in #251 review).
    - Both are added to `PARAMS` in `checks.py`, and out-of-range values refuse (exit 30) through `_bad_params`.
  - **Cites:** the BU line's `bu_total` row, and every counted claim row. So each counted claim takes the finding's disposition (blocked or flagged), not "unevidenced".
  - **Reason:** "unevidenced claims are S of the BU line (P%), above the cap of C%", where S is the saving and P and C are percentages.
  - **To clear:** "attach live LAB or FIELD cards to these claims, or cut them by at least A", where A is the smallest cut that brings the share to the cap.
  - **Overrides:** B2 applies an override only to a finding that cites exactly one claim. A G-11 finding cites every counted claim, so it can be overridden only when it cites one, which at the default floor and cap never happens (#251 build note).
- **Quickstart.** Its rules do not carry G-11. Under them nothing would fire, since its 8 unevidenced FTE are load-bearing and G-02 blocks them.

## F-2. A claim can exceed what its cell holds (R-2)

- **Finding.** A claim of 500 FTE on a cell whose baseline is 20 runs clean.
- **Change.** Two new refusals in G-1 (exit 30, no verdict lines), built in `_whole_plan` in `gate/plan.py`, beside the `saved_in` refusal:
  - a claim whose `claimed_saving` is more than the `baseline` of its `saved_in` cell. The column is `claimed_saving`, and the reason is "more than the baseline B of its saved_in cell".
  - when the plan's unit is FTE, a claim whose `claimed_saving` is more than the `headcount` of its `saved_in` cell. The reason is "more than the headcount H of its saved_in cell".
- **Equal is allowed.** A saving equal to the baseline, or to the headcount, is not refused.
- **Per claim only.** Two claims of 15 on one cell of 20 are not refused. That case is G-03's (double counting), which blocks it and may not be overridden. A refusal on the sum would turn G-03's BLOCK into a refusal, as on the class 3 development plans.
- **What it does not catch.** `baseline` and `headcount` are the plan author's own figures, so an author can raise them to pass. G-05 holds them to the BU total, which the author also writes. `README.md` says so.
- **Invariant tests.** `plans()` in `tests/unit/test_gate_invariants.py` draws a saving of 0 to 4 on cells whose baseline equals a headcount of 0 to 30, so it draws claims above both.
  - **Change:** the strategy draws each claim at most its `saved_in` cell's headcount, and so at most its baseline.
  - **Kept:** the four tests named in `docs/gate/invariants.md` each still run 200 examples, none of them refused.
  - **Review:** this changes tests that `docs/gate/invariants.md` names. So the PR is not product lane, Fable reviews it, and T6(i)'s threshold reads a changed suite, which R-5's re-run covers.
- **T6(i).** Across 400 development-seed plans (all classes) and every committed fixture, no claim exceeds its baseline (Fable's check on #247). The run-1 plans cannot be generated outside the runner, so R-5's re-run is the check for them.

## F-3. Synthetic cards are shown as live evidence (R-3)

- **Finding.** A card with `is_synthetic: true` supports a claim, and the page calls it "Supported by live evidence". Nothing in any output says the card is synthetic.
- **The headline**, in every rules set:
  - **A new disposition,** key `synthetic`, labelled "Supported only by synthetic cards", colour light green (`#a5d6a7`). It is placed between supported and unevidenced.
  - **Which claims:** a claim that is supported (G-4) only through synthetic cards, that is, whose live supporting cards graded LAB or FIELD are all synthetic.
  - **The bar, the totals and the key** show it. G-8 item 12 changes to five labels, or six with overrides.
- **The receipt** gains the key `synthetic_cards`: the sorted IDs of every card in the card folder with `is_synthetic: true`, whether a claim cites it or not.
- **The CSV** (`blocked_claims.csv`) is unchanged, so its columns stay as T4 and T6 read them.
- **New check G-12, `no_synthetic_support`,** opt-in.
  - **Fires when** a claim has at least one live supporting card graded LAB or FIELD and all of them are synthetic, or its `demand_basis` card is synthetic.
  - **Cites:** the claim row and those cards.
  - **To clear:** "replace the synthetic cards with measured ones (`docs/kit/`)".
  - **Overrides:** may be overridden under B2.
- **Not covered, and listed.** The adapter places pools from cards (G-8 item 23), and synthetic cards place pools too. That only matters for G-04 and G-08, which no shipped rules file carries. WRITEUP lists it.

## F-4. A hand-made card clears the gate (R-4)

- **Finding.** A LAB card with an all-zero receipt hash, signed by the claim owner's own role, clears the evidence block and the signature flag.
- **V-17, placeholder hashes**, in `cards/model.py`'s validator.
  - **Scope:** it refuses a card with `is_synthetic: false` whose `receipt_hash`, `sampling_protocol_hash` or `harness_commit` is a placeholder. Synthetic cards keep their placeholders, since they say what they are.
  - **What it reads:** the hex digits, after the `sha256:` prefix where there is one.
  - **A placeholder is** any of:
    - hex with at most 4 distinct characters;
    - a block of 1 to 16 characters repeated to the full length (raised from 8 in #249 review);
    - the SHA-1 of empty input, or git's empty-tree hash, for a 40-hex field;
    - the SHA-256 of empty input.
  - **What it does not do:** catch a made-up hash that looks random. The README sentence below says so.
- **Self-signing.** G-10 also fires when the card's `signed_by.role` equals the claim's `claim_owner`.
  - **Reason:** "card signed by the claim's own owner role".
  - **To clear:** "have it signed by a role that does not own the claim".
  - **Matching:** roles compare byte for byte, as codes do (G-1). A deployment can declare a second role for the same people (B2), and the README says the check cannot see that.
- **README.** It says plainly that the gate checks a card's form, dates, grade, signature and task class, not the measurement behind it, and it names the two gaps above. Checking the measurement is the kit's job and the auditor's (`docs/kit/`).

## F-5. A production rules folder

- **New folder `templates/rules/`.** It holds a `rules.toml` that carries every check except G-04 and G-08, each as a BLOCK, G-10 included, with G-11 and G-12. It also holds the fixtures its rules name.
- **Fixtures.** No committed card may say `is_synthetic: false` (ADR-0034), so the fixtures use the quickstart's synthetic cards.
  - **G-12's failing fixture** cites a synthetic LAB card.
  - **G-12's passing fixture** has no claim supported by a LAB or FIELD card. Its claims are small and cite only PRIOR cards, and the fixture test runs each rule alone.
- **README.** Step 3 of "To try your own plan" (line 62) starts from `templates/rules/`, and the quickstart's rules stay a demo.

## Closing line

- **`run.py`** prints "no findings" in place of "clean". The status word stays only for blocked and flagged.
- **Two clauses** are added when they apply:
  - "; N claims (X UNIT) pass with no live LAB or FIELD evidence" (the unevidenced disposition);
  - "; N claims (X UNIT) are supported only by synthetic cards".
- Exit codes are unchanged (G-4).

## Build

- **Two PRs, each under 400 lines.**
  - **First:** F-2 with its invariant-test change. Fable reviews it, since it touches tests that `docs/gate/invariants.md` names.
  - **Second:** F-1, F-3, F-4, F-5 and the closing line. Fable reviews it, since it changes the card validator and adds checks.
- **Tests.** Each finding's probe from pass 1 becomes a test that fails before the change and passes after it:
  - R-1: split claims under 5% each;
  - R-2: 500 FTE on a baseline of 20;
  - R-3: the quickstart's synthetic LAB card;
  - R-4: a zero-hash, self-signed LAB card.
- **Fixtures.** Each new rule has a passing and a failing fixture.
- **T6(i)'s frozen rules.** The T6(i) development-seed tests run unchanged and give the same outcomes.

## Docs

- **`docs/gate/design.md`:**
  - G-1 gains F-2's refusals.
  - G-3 gains G-11, G-12 and G-10's new trigger.
  - G-4 gains the new disposition, the receipt key and the closing line.
  - G-8 item 12 changes as F-3 says.
- **`docs/gate/kit-and-audit.md` B1** records G-10's new trigger and V-17.
- **`README.md`:** line 54's support sentence, F-2's and F-4's sentences, line 62's pointer, and the README half of R-3 (ADR-0034).
- **The ledger:** each fix PR marks its rows "fixed in #N".

## R-5: T4 and T6(i) at the freeze

- **Why:** these changes alter gate code after T4's final run and T6(i)'s run 1, as R-5 says.
- **T6(i) run 2** cannot reuse run 1's seeds. Every run uses fresh seeds, and a reused seed voids the run (`prereg/T6-gate-acceptance-and-adversarial.md`, the seed rule and void 1). So run 2 uses the next block ADR-0032 names, under a new freeze ADR that hashes its inputs as ADR-0032 did. Both runs stay logged.
- **T4** re-runs on the quickstart as it then stands.
- **Approval:** each run is on the high-stakes list, so it waits for Jeff's Y, asked with the freeze ADR. If T6(i)'s outcome changes, the change is reported, not fixed in place.

## Hours estimate 5 h build, 1.5 h review, logged to M13 (stage 14: "findings are fixed or listed")
