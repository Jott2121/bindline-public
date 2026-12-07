# Quickstart, claim by claim

This guide runs the gate on the synthetic example in `examples/quickstart`, explains each of its
eight claims, and then shows how to run your own plan. The terms (cell, claim, card,
load-bearing) are in [concepts.md](concepts.md). Install first: [install.md](install.md).

## Run it

A synthetic plan, four synthetic example cards and an example rules set are in
`examples/quickstart`:

```sh
uv sync --locked
uv run bindline check examples/quickstart/plan.csv --cards examples/quickstart/cards \
  --rules examples/quickstart/rules --as-of 2026-12-01T00:00:00Z --out out
```

It prints one line and exits with code 20, which means at least one block:

```text
blocked: 8 findings; 1 claim (2 FTE) is supported only by synthetic cards; outputs in out
```

### With Docker

```sh
docker build -t bindline .
mkdir -p out
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/out:/out" bindline
```

The image runs the quickstart above on the synthetic example, writes its three output files to
`out/` and exits with the gate's own code, which is the blocked code here (20, `docs/gate/design.md`,
G-4), because the plan has blocked claims. Built and run on Apple silicon with Colima, its outputs
are byte-identical to T4's ([install.md](install.md), "Verified build"). With Colima, run from a
folder under your home folder, which it shares.

The container runs as a non-root user, `bindline`, whose uid the `Dockerfile` sets. On a Linux host
the files in `out/` are then owned by that uid, and `out/` must be writable by it. To run as
yourself, as shown, create `out/` first and pass `--user "$(id -u):$(id -g)"`.

## Read the outputs

Open `out/blocked_claims.html` first: it is the one-page headline, by quarter, BU and claim
owner, followed by each block and what would clear it. The same lines are in
`out/blocked_claims.csv`, and `out/receipt.json` hashes every input and output. The exit code tells
a script whether the run was clean, flagged only, blocked or refused (`docs/gate/design.md`, G-4;
the table is in [run.md](run.md), "Exit codes").

On the quickstart the headline reads, for FIN-OPS in 2027-Q1: 17 FTE claimed, 13 blocked by the
gate, 2 flagged for review, 0 supported by live evidence, and 2 supported only by synthetic cards.

`uv run bindline view out` turns the folder into one static page, `out/view.html`, with every
claim's verdict, every cited card and every hash in the receipt checked against the files
([run.md](run.md), "Read a run as one page").

## The eight claims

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

Claim by claim, every cell in FIN-OPS, EU, 2027-Q1, from `out/blocked_claims.csv`:

| Cell (work stream / job family) | Claimed | Verdict | Rule and reason | What would clear it |
| --- | --- | --- | --- | --- |
| reconciliation / lead | 2 FTE | Supported only by synthetic cards | none fires; its LAB card C-0001 is live and synthetic | nothing under these rules; under `templates/rules/`, G-12 asks for a measured card |
| pr-review / engineer | 2 FTE | Blocked | R-EVID-01: load-bearing claim; best live grade FIELD-OSS | attach a live LAB or FIELD card of task class `oss.pr-review` |
| triage / agent | 4 FTE | Blocked and flagged | R-EVID-01: best live grade PRIOR; R-SIG-01: card C-0003 is not signed | attach a live LAB or FIELD card of task class `ticket.triage`; have C-0003 signed by whoever vouches for it |
| reconciliation / clerk | 2 FTE | Blocked twice | R-EXP-01: card C-0004 expired 2026-11-01; R-EVID-01: best live grade none | re-measure `recon.faulted` or cite a live card |
| reconciliation / intern | 1 FTE | Blocked | R-CELL-01: a cell of 6 people is below 10 | claim on a cell of at least 10 people |
| reconciliation / analyst | 3 FTE | Blocked | R-DBL-01: 2 claims on this cell | keep one claim on this cell |
| reconciliation / manager | 1 FTE | Blocked | R-DBL-01: saved in the analyst cell, so the same 2 claims | keep one claim on this cell |
| reconciliation / senior-analyst | 2 FTE | Flagged | R-DEM-01: an FTE-reduction claim whose demand basis is PRIOR | cite a FIELD demand basis: the work stream's own volume history |

The CSV has one line per rule and cited row, so the console's count of findings and the CSV's
line count can differ: here the CSV has nine lines for eight findings.

## Amounts and the quarter after

Amounts may be in FTE, hours or a currency such as `USD`, one unit per plan. After the quarter,
`bindline realized` compares each claim with what was actually saved, from an actuals file like
`examples/quickstart/actuals.csv`, and totals claimed against realized by quarter, BU and owner:

```sh
uv run bindline realized examples/quickstart/plan.csv \
  --actuals examples/quickstart/actuals.csv --out realized
```

It writes `realized.csv`, one line per claim with a status (`met`, `short`, `missing`,
`ambiguous`, or `not_in_plan` for an actuals line no claim names), and `realized_summary.csv`. On
the example, 2 claims are met, 1 is short, 3 have no actuals, and the 2 claims on one cell are
ambiguous, so 5 FTE are realized against 17 claimed.

## Try your own plan

1. Export it to the columns in `templates/plan.xlsx`.
2. Run `bindline import EXPORT.xlsx --map templates/plan-map.toml --out plan.csv`.
3. Copy `templates/rules/` to your own rules folder: it carries every check except the queue
   checks G-04 and G-08, each as a block except G-09, which only flags. Map your work streams in
   its `task_classes.toml`, cite your cards, and edit the rules. The quickstart's rules are a demo.
   The folder's passing fixtures pass one rule at a time (G-11 with the G-02 rule it needs), not
   under the whole set.

Each rule names a passing and a failing fixture plan.

To turn your own pilot into a card the gate accepts, follow the evidence-card kit in
`docs/kit/README.md`: a protocol template, a trial log, and `bindline cards measure`, which writes
the card. `examples/kit` shows it end to end with two synthetic pilots.

[Run](run.md) covers the command's flags, the outputs, the exit codes and a CI step.
