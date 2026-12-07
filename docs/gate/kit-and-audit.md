# Evidence-card kit and audit controls: design

Status: proposed, revised after Fable's first round (B-1 to B-3, m-1 to m-6, its answers to Q1–Q4); for its check of the fixes before any code. Source: `docs/product-direction.md`, "Enterprise items" (the kit, 8 h, and audit controls, 6 h), and Fable's project review of 2026-11-16 (step 5). Jeff, 2026-11-16: "go ahead and build the kit". Product lane: nothing here touches `prereg/`, `vocab/task_class.yaml`, T1–T7 or a frozen file.

## Why

A buyer with no cards gets a block on nearly every load-bearing claim on day one (product-direction ledger, finding 1). Since #191 and #192, an organization can name its own task classes and teams. It still has no way to turn a pilot into a card it can defend. An auditor also cannot see who vouched for a card, who waved a block through, or how to check a receipt by hand (ledger, finding 3).

## Part A: the evidence-card kit (8 h)

The path a team follows, in the guide's order:
1. Declare the task class and owner role in `rules/task_classes.toml`.
2. Copy the protocol template and fill it in before the pilot starts.
3. Run the pilot and log one row per sampled work item.
4. Run `bindline cards measure`, which writes the card.
5. The signer reviews and signs it (Part B).
6. Add it to the card folder and re-run `bindline check`.

### A1. The guide: `docs/kit/README.md`

One page for an FP&A or HR-ops reader, with no code. It covers:
- **What a card is.** A dated, expiring measurement of one task class by one performer.
- **Which grade fits:**
  - FIELD: the organization's own production pilot. It needs `receipt_hash` and `org_scope`, and lives at most 180 days.
  - LAB: a controlled harness. It needs `receipt_hash`, `sampling_protocol_hash` and `harness_commit`, at least 30 items, and lives at most 90 days.
  - PRIOR: a vendor's or a paper's claim. PRIOR never supports a load-bearing claim (G-02).
- **What the gate does with the card.**
- **How often to re-measure.**
- **The steps above,** with the exact commands.

It states plainly that a card records one pilot. It is not a forecast, and the gate checks provenance and dates, not truth. It also says that a signature (B1) is an attestation the organization's own process must stand behind: bindline records who signed, it does not authenticate them. It names BLOCK as the production setting for G-10 (B1).

### A2. The protocol template: `templates/kit/protocol.md`

Headings a team fills in before the pilot:
- the population of work items, and the period;
- how items are sampled (simple random from the queue, the seed or method recorded, at least 30 items);
- what counts as **accepted**: a reviewer keeps the agent's output with at most 20% of it redone. This is the kit's definition of `success_at_80`, fixed in the hashed protocol and repeated in the card's notes; it is not a claim about any other source's meaning;
- what counts as **reworked**: an accepted item corrected later, within the pilot window;
- how verify minutes are timed (reviewer time per item, start to decision);
- the performer and its exact version;
- exclusions, decided before the pilot.

The filled-in file's SHA-256 becomes `sampling_protocol_hash`. Editing it after the pilot changes the hash, so the card no longer matches the protocol it cites.

### A3. The trial log: `templates/kit/trials.csv`

One row per sampled item, with the header:

`item_id,sampled_at,accepted,reworked,verify_minutes`
- `item_id`: unique, the organization's own reference, never a person's name;
- `sampled_at`: UTC with `Z`;
- `accepted` and `reworked`: `Y` or `N`; `reworked = Y` needs `accepted = Y`;
- `verify_minutes`: a number at least 0.

### A4. `bindline cards measure`

```text
bindline cards measure TRIALS.csv --protocol PROTOCOL.md --header HEADER.toml \
    [--task-classes rules/task_classes.toml] --out cards/C-0101.json
```

- **The header TOML** holds what the log cannot know: `card_id`, `title`, `task_class`, `owner_role`, `grade` (FIELD or LAB), `performer`, `org_scope` or `harness_commit`, `measured_at`, `expires_at`, `expiry_events` and `is_synthetic`.
- **Computed, deterministically:**
  - `success_at_80` as the Wilson interval of the accepted share of all sampled rows;
  - `rework_rate` as the Wilson interval of the share of **all** sampled rows that were not accepted or were reworked later. The gate's frontier adapter reads acceptance as 1 minus this estimate (design G-8 item 25), so it must count every item a reviewer did not finally keep;
  - `verify_minutes_median` and `verify_minutes_p90`, by nearest rank;
  - **Rounding, fixed so cards are byte-identical:** each estimate is k/n rounded half-even to 4 decimals; `ci_low` is the Wilson low rounded down to 4 decimals and `ci_high` the Wilson high rounded up, each clamped to [0, 1] and widened if needed so that `ci_low <= estimate <= ci_high`. This keeps a share of 0 or 1 valid and stays within EST-N's 0.006;
  - `receipt_hash` as the SHA-256 of the trial log's bytes;
  - `sampling_protocol_hash` as the SHA-256 of the protocol's bytes.
- **Refused** (exit 2, naming the row): a repeated `item_id`; a bad value; `reworked = Y` with `accepted = N`; fewer than 30 rows, for FIELD and LAB alike; a median verify time of 0; a `sampled_at` after `measured_at`; a header with `version_status = "unknown"` (`effective_grade` would make the card PRIOR, which clears nothing); any problem `check_text` reports on the finished card, such as V-07 horizon or V-12. Nothing is written on a refusal.
- **It never overwrites** an existing `--out`.
- **It writes nothing about the signer.** Signing is a separate, deliberate step (B1).

### A5. Two worked examples: `examples/kit/`

Both are synthetic and labelled SYNTHETIC in every title and note. Each has a declared class, a filled protocol, a 40-row trial log, a header and the card `measure` wrote:
- **Finance ops:** `ap.invoice-match`, three-way invoice matching.
- **HR ops:** `hr.onboarding-pack`, assembling a new-hire document pack.

A plan and rules folder, built like the quickstart's, show the two cards clearing claims that the quickstart blocks. A test re-runs `measure` and asserts byte-identical cards.

## Part B: audit controls (6 h)

### B1. Who signed a card

- **The field.** A card gains an optional `signed_by`: `{ signer, role, signed_at }`.
  - `signer` is the organization's own staff identifier, 1 to 80 characters. The guide recommends an ID over a name.
  - `role` is an owner role, frozen or declared.
  - `signed_at` is UTC, at or after `measured_at`.
- **New card rule V-16:** `signed_at` must not be before `measured_at`, and `role` must be a known role.
- **New gate check G-10 `card_signed`:** it fires when a claim's supporting cards include one with no `signed_by`, or one signed after `as_of`.
  - Since red-team pass 1 (`docs/gate/red-team-fixes.md`, F-4) it also fires when the card's `signed_by.role` equals the claim's `claim_owner`, byte for byte: "card signed by the claim's own owner role", to clear "have it signed by a role that does not own the claim". A second role declared for the same people is not caught.
  - The quickstart's rules carry G-10 at FLAG, a first-run setting, and its cards are signed in the same PR, so the quickstart keeps its supported claims. The kit's guide names BLOCK as the production setting; the kit's example carries no G-10 rule, since its fail fixture would need an unsigned card (Fable, #195). Severity is the deployment's choice, like any rule.
  - No T6 rules file carries G-10: T6's rules are frozen as T6 says, and G-10 is product work.
- **Card rule V-17** (F-4): a card with `is_synthetic: false` is refused when its `receipt_hash`, `sampling_protocol_hash` or `harness_commit` is a placeholder, read as the hex after any `sha256:` prefix: at most 4 distinct hex digits, a block of 1 to 16 digits repeated to the full length, the SHA-256 or SHA-1 of empty input, or git's empty-tree hash. Synthetic cards keep their placeholders. A made-up hash that looks random is not caught.
- **`bindline cards sign CARD.json --signer ID --role ROLE --at INSTANT`** adds the field and nothing else, and refuses a card already signed. A changed card has a new hash in the next receipt, so a later edit shows.
- **The schema.** `signed_by` is a new optional field, so `schemas/card.v0.schema.json` is regenerated (it is not a frozen file), and every existing card stays valid.

### B2. Overrides with a named approver

- **The file.** `rules/overrides.toml` is a list of `[[override]]` entries:
  - `rule_id`, and the claim it applies to: the claim row's own cell (`bu`, `region`, `work_stream`, `job_family`) and `quarter`, never its `saved_in` cell;
  - `max_claimed_saving`, a number above 0 and at most 1e9 with at most 20 decimal places, trailing zeros aside: the override lapses if the claim grows past it;
  - `approver` (staff ID) and `approver_role` (an owner role, frozen or declared), which must differ from the claim's `claim_owner`;
  - `reason`, at least 20 characters;
  - `approved_at` and `expires_at`, at most 92 days apart. An override is live when `approved_at <= as_of < expires_at`.

  The file is in the rules folder, so the receipt hashes it. `overrides.toml` joins `NOT_RULES`, so `load_rules` does not read it as a rules file.
- **The effect.** A BLOCK finding that matches a live override is **overridden**:
  - it leaves `blocked_claims.csv` and does not count toward exit 20;
  - it goes to `overridden_claims.csv` with the approver, role, reason and expiry. That file is written whenever `overrides.toml` exists, even with no rows, is hashed in the receipt, and a stale copy is removed from `--out` when there is no overrides file;
  - **an overridden claim is never shown as supported.** It gets its own disposition, "overridden", in the headline totals and the bar, beside supported, flagged, blocked and unevidenced;
  - **a run with any override applied exits 10 at best,** never 0: an override is a judgement that the report must surface;
  - the HTML report shows overridden claims in their own section, above the flags, with the approver named.
- **No silent overrides:**
  - A FLAG cannot be overridden; it already does not block.
  - G-03 (double counting) and G-05 (totals do not add up) cannot be overridden, because they are arithmetic.
  - An override names one claim, so it applies only to a finding that cites exactly one claim. A G-06 merge cites several and cannot be overridden. A G-11 finding (`docs/gate/red-team-fixes.md`, F-1) may be overridden only when it cites one counted claim; at the default settings it cites at least three, so it cannot.
  - An override that matches no finding, or has expired, is listed in the report as unused or expired. It is never applied.
  - A malformed file is a refusal (exit 30).
- **No file, no change:** without `overrides.toml`, `blocked_claims.csv` and `blocked_claims.html` are byte-identical to today's. `receipt.json` still changes, because it hashes the gate's own source files. T6 uses no override.

### B3. Checking a receipt by hand: `docs/kit/receipt-check.md`, and `bindline receipt verify`

- **The page.** It shows how to recompute each SHA-256 in `receipt.json` with `sha256sum`, `shasum -a 256` or PowerShell `Get-FileHash`, how the canonical plan is formed, and how `run_id` follows from the digests and `as_of`.
- **The command.** `bindline receipt verify OUT_DIR --plan P --cards C --rules R` recomputes the same digests and prints `MATCH` or each `MISMATCH`, with exit 0 or 1. It is a convenience: the page alone must be enough, and the command is the first thing cut if hours run short.

## Order and PRs

1. **This note,** with Fable's round.
2. **Part A:** templates, `cards measure`, the guide and the two worked examples, with tests.
3. **B1:** signer, V-16, G-10 and `cards sign`, and the quickstart's cards signed.
4. **B2:** overrides.
5. **B3:** the receipt page, then `receipt verify` if hours allow.

Each PR goes through D4 as today. A PR over 400 lines says why in its body.

## Questions for Fable, and its answers (round 1)

1. **`success_at_80`.** The repository never defines it in words; plan §3 is outside it. Is "accepted with at most 20% redone" a fair operational reading for a kit, or should the kit fill only `rework_rate` and the verify minutes, and leave `success_at_80` to LAB harnesses?
2. **G-10's default severity,** FLAG in the quickstart. Too soft for an auditor, or right for a first run?
3. **Overrides in a separate CSV,** rather than a new column in `blocked_claims.csv`, keeps today's CSV unchanged for T6 and for anyone already parsing it. Is anything lost?
4. **Any control an internal auditor would expect that is missing here,** within 6 h?

Answers, adopted above:
1. Fill `success_at_80`, since V-10 needs it for LAB; call it the kit's definition, fixed in the hashed protocol.
2. FLAG for a first run; the guide names BLOCK as the production setting.
3. The separate CSV is right, if the receipt hashes it, the totals show overridden claims, and it is written whenever the overrides file exists.
4. The approver's role differs from the claim owner; an override carries a maximum claimed saving; an override lives at most 92 days, and only while `approved_at <= as_of < expires_at`.
