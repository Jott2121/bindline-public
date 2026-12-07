# bindline

Assurance for AI savings claims in workforce plans. Before a plan is submitted, the gate checks each claimed saving against current evidence and reports what is supported, what is blocked, and for each block the evidence that would clear it, citing the rule, card, grade and expiry. It is built for FP&A and internal audit, with HR as co-owner. It reads aggregate cells only, blocks claims from cells below a minimum size, and accepts only a closed set of columns, none of which is for a person or a vacancy. Pre-release. This public repository is an export of a private build record; `PROVENANCE.md` says what that means.

Built on my own time and equipment from public and synthetic data only; it uses no employer data, systems or confidential information, and is not affiliated with or endorsed by any employer.

## Quickstart

A synthetic plan, four synthetic example cards and an example rules set are in `examples/quickstart`:

```sh
uv sync --locked
uv run bindline check examples/quickstart/plan.csv --cards examples/quickstart/cards \
  --rules examples/quickstart/rules --as-of 2026-12-01T00:00:00Z --out out
```

Open `out/blocked_claims.html` first: it is the one-page headline, by quarter, BU and claim
owner, followed by each block and what would clear it. The same lines are in
`out/blocked_claims.csv`, and `out/receipt.json` hashes every input and output. The exit code tells
a script whether the run was clean, flagged only, blocked or refused (`docs/gate/design.md`, G-4).

Of the plan's eight claims, one is supported, but only by a synthetic card, so the headline
shows it as "Supported only by synthetic cards" and the console's last line counts it. The others
are blocked or flagged, each with the evidence that would clear it:

- two rest on evidence too weak to carry them (FIELD-OSS or PRIOR only);
- one cites an expired card, and with no live card left it is also blocked for weak evidence;
- one sits on a cell below the minimum cell size;
- two claim the same saving on one cell, and both are blocked;
- one is an FTE claim whose demand basis is PRIOR, which is flagged;
- the vendor's PRIOR card is unsigned, so the claim that cites it as supporting evidence is also
  flagged: nobody in the organization has vouched for it (`bindline cards sign` records who
  does). The check reads supporting cards only, not a claim's demand basis.

The CSV has one line per rule and cited row, so the console's count of findings and the CSV's
line count can differ.

Amounts may be in FTE, hours or a currency such as `USD`, one unit per plan. After the quarter,
`bindline realized` compares each claim with what was actually saved, from an actuals file like
`examples/quickstart/actuals.csv`, and totals claimed against realized by quarter, BU and owner.

To turn your own pilot into a card the gate accepts, follow the evidence-card kit in
`docs/kit/README.md`: a protocol template, a trial log, and `bindline cards measure`, which writes
the card. `examples/kit` shows it end to end with two synthetic pilots.

Terms:

- **Cell:** one row of the plan, one BU, region, work stream and job family in a quarter. Cells
  hold head counts only, never a person.
- **Claim:** a cell's claimed saving, with its owner, type and the evidence cards it cites. A
  claim lands on its own cell unless `saved_in` names another cell.
- **Card:** a piece of evidence for one task class, with a grade and an expiry. LAB is measured in
  a controlled run. FIELD is measured on the organisation's own work. FIELD-OSS is measured on
  public open-source work and shows shape, not level. PRIOR is an assumption or a vendor figure.
  Only a live LAB or FIELD card supports a claim. A synthetic one still clears the evidence block
  (G-02) and leaves the exit code unchanged; it changes only the label, so a claim whose support
  is all synthetic is shown as "Supported only by synthetic cards", and `receipt.json` lists every
  synthetic card in the folder. Only the check `no_synthetic_support` (G-12) blocks or flags such
  a claim; the production rules in `templates/rules/` carry it, and the quickstart's do not.
- **Load-bearing:** a claim that is a material share of its BU's claimed savings. Such a claim needs
  a supporting card. Claims that are not load-bearing may pass with no evidence, but the check
  `evidenced_share` (G-11) caps their total share of the BU line, as `templates/rules/` sets it.

To try your own plan:

1. Export it to the columns in `templates/plan.xlsx`.
2. Run `bindline import EXPORT.xlsx --map templates/plan-map.toml --out plan.csv`.
3. Copy `templates/rules/` to your own rules folder: it carries every check except the queue
   checks G-04 and G-08, each as a block except G-09, which only flags. Map your work streams in
   its `task_classes.toml`, cite your cards, and edit the rules. The quickstart's rules are a demo.
   The folder's passing fixtures pass one rule at a time (G-11 with the G-02 rule it needs), not
   under the whole set.

Each rule names a passing and a failing fixture plan.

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

## Run with Docker

```sh
docker build -t bindline .
mkdir -p out
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/out:/out" bindline
```

The image runs the quickstart above on the synthetic example, writes its three output files to
`out/` and exits with the gate's own code, which is the blocked code here (G-4), because the plan has
blocked claims. Built and run on Apple silicon with Colima, its outputs are byte-identical to T4's
(`docs/guide/install.md`). With Colima, run from a folder under your home folder, which it shares.

The container runs as a non-root user, `bindline`, whose uid the `Dockerfile` sets. On a Linux host
the files in `out/` are then owned by that uid, and `out/` must be writable by it. To run as
yourself, as shown, create `out/` first and pass `--user "$(id -u):$(id -g)"`.

## Why sizing uses the additive baseline

Sizing uses the additive baseline because the capacity model did not beat it on real open-source data: its error was higher on both metrics, though the interval for merges per month includes zero (T1 failed, `RESULTS.md`, ADR-0026). Sizing through a shock is outside the plan, since the transient test failed (ADR-0024).

![T1: the capacity model's error minus the additive baseline's, with intervals; both point differences are above zero, and the merges interval reaches just below it](docs/img/t1-delta-mae.svg) <!-- [r:t1-20261111t131340z] -->

## Local loop

```sh
uv sync --locked && uv run pre-commit run --all-files && uv run pytest
```

## More

- [Guides](docs/guide/README.md): install, run, `bindline view`, the adapter and limits.
- [Dataset card](examples/sample/DATA_CARD.md): the synthetic sample plans.

Licence: Apache-2.0
