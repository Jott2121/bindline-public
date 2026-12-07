# Concepts

The terms the gate's reports use, the evidence grades, and what the gate checks and does not.
The full specification is `docs/gate/design.md`; where this guide and that file differ, that file
wins.

## Terms

- **Cell:** one row of the plan, one BU, region, work stream and job family in a quarter. Cells
  hold head counts only, never a person.
- **Claim:** a cell's claimed saving, with its owner, type and the evidence cards it cites. A
  claim lands on its own cell unless `saved_in` names another cell. The owner is a role code,
  never a name (`docs/gate/design.md`, G-1).
- **Card:** a piece of evidence for one task class, with a grade and an expiry. Cards come from
  the evidence-card kit (`docs/kit/README.md`).
- **Load-bearing:** a claim that is a material share of its BU's claimed savings. Such a claim needs
  a supporting card. Claims that are not load-bearing may pass with no evidence, but the check
  `evidenced_share` (G-11) caps their total share of the BU line, as `templates/rules/` sets it.
- **Rule:** an entry in a rules file that names one check, its owner, the policy it cites, its
  severity (BLOCK or FLAG) and a passing and a failing fixture plan. The rules folder is yours:
  the gate has no built-in rules.
- **As-of:** the date the check is made for, given on every run (`--as-of`). The gate reads no
  clock.

## Evidence grades

From strongest to weakest:

| Grade | What it is | Can it support a load-bearing claim? |
| --- | --- | --- |
| FIELD | measured on the organisation's own work | yes, while live |
| LAB | measured in a controlled run | yes, while live |
| FIELD-OSS | measured on public open-source work; it shows shape, not level | no |
| PRIOR | an assumption or a vendor figure | no |

Only a live LAB or FIELD card supports a claim. A card whose agent version is unknown counts as
PRIOR whatever it says (ADR-0009). Each grade has a longest life, after which the card expires;
the kit lists them (`docs/kit/README.md`, "Which grade fits").

A synthetic card still clears the evidence block (G-02) and leaves the exit code unchanged; it
changes only the label, so a claim whose support is all synthetic is shown as "Supported only by
synthetic cards", and `receipt.json` lists every synthetic card in the folder. Only the check
`no_synthetic_support` (G-12) blocks or flags such a claim; the production rules in
`templates/rules/` carry it, and the quickstart's do not. Every committed card in this repository
is synthetic, including the four in the quickstart (ADR-0034).

## What the gate checks

The gate is deterministic code: no model, no network, no clock (`docs/gate/design.md`, ADR-0003).
It reads plan files only and never connects to a system of record (ADR-0019). The same inputs give
the same bytes.

| Check | Name | Fires when |
| --- | --- | --- |
| G-01 | `not_expired` | a supporting card has expired by the as-of date |
| G-02 | `grade_supports` | a load-bearing claim has no live LAB or FIELD card |
| G-03 | `single_claim` | two or more claims name the same saved-in cell and quarter |
| G-05 | `conserves` | a BU's cells do not sum to its `bu_total` row, or the row is missing |
| G-06 | `boundary_stable` | merging one BU's cells across job families would change the evidence verdict |
| G-07 | `cell_size_at_least` | the claim's saved-in cell is below the minimum cell size |
| G-09 | `demand_basis_graded` | an FTE-reduction or backfill-avoidance claim's demand basis is PRIOR (FLAG only) |
| G-10 | `card_signed` | a supporting card is unsigned, signed after the as-of date, or signed by the claim owner's own role |
| G-11 | `evidenced_share` | claims that pass only because they are not load-bearing add up to more than the cap's share of the BU line |
| G-12 | `no_synthetic_support` | a claim's live LAB or FIELD support is all synthetic, or its demand-basis card is synthetic |

G-04 and G-08, the queue checks, stay in the code as optional rules. No shipped rules set carries
them, because the capacity model they read failed T1 and T3 (`WRITEUP.md`, "What the product is
now"). Before any check runs, a malformed plan, card or rules file is refused: exit 30, no verdict
lines at all. The plan's column set is closed, and none of its columns is for a person or a
vacancy, so any other column is a refusal (G-1).

Each check's severity is the rule's choice, within limits the design sets (G-08 and G-09 are
FLAG only). `templates/rules/` carries every check except G-04 and G-08, each as a block except
G-09, which only flags.

## What the gate does not check

The gate checks a card's form, dates, grade and task class, and that a signature is present, dated
and not in the claim owner's role; it does not check the measurement behind the card. A live LAB or
FIELD card of the claim's task class clears the evidence block (G-02) whatever its measured values
are: the gate never compares a card's measured effect with the size of the claim it supports, so
sizing a claim against its card is the reviewer's job. A signature is recorded, not authenticated,
so its signer and role are whatever the card says. The gate refuses the crudest placeholder hashes
on a card that is not synthetic, but it cannot catch a made-up hash that looks random, or a second
owner role declared for the same people so that a claim's owner can sign its own evidence. Checking
the measurement is the kit's job and the auditor's (`docs/kit/`).

A claim above its cell's baseline, or above its headcount when the unit is FTE, is refused, but
baseline and headcount are the plan author's own figures, so an author can raise them; G-05 holds
them to the BU total, which the author also writes.

The rest of the stated limits, each with its source, are in [limits.md](limits.md).

## Next

[Quickstart](quickstart.md) walks through the example plan claim by claim.
