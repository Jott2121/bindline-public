<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.svg">
    <img alt="bindline. Every AI savings claim, checked against evidence before the plan ships." src="docs/img/hero-light.svg">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/Jott2121/bindline-public/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/Jott2121/bindline-public/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licence: Apache-2.0" src="https://img.shields.io/static/v1?label=licence&message=Apache-2.0&color=blue"></a>
  <a href="docs/guide/install.md"><img alt="Python version" src="https://img.shields.io/badge/Python-3.12-blue"></a>
  <img alt="Status: pre-release" src="https://img.shields.io/badge/status-pre--release-orange">
</p>

**Bindline checks every AI-savings claim in a workforce plan against current evidence before the plan is submitted.** For each claim it reports supported, flagged or blocked, and for each block the exact evidence that would clear it, citing the rule, the card, its grade and its expiry, with a receipt that hashes every input and output.

No model sits in the gate, every run is hashed, and the project's own tests were registered before they ran, with the failures published beside the passes ([why to trust it](#built-to-be-trusted)).

## The problem

A workforce plan can carry a line like "the agent saves two FTE in reconciliation". That line may rest on a measured pilot, a vendor's figure, a pilot nobody wrote down, or evidence that expired last quarter, and in the spreadsheet all four look the same. The people who sign the plan, FP&A and internal audit with HR as co-owner, need to know which is which before it is submitted, and what it would take to make a weak claim acceptable.

## What it does

Bindline is a gate you run on the plan file. Here is the synthetic quickstart plan: eight claims, one verdict each, and for everything that does not pass, what would clear it.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/quickstart-verdicts-dark.svg">
    <img alt="The quickstart's eight synthetic claims, one row each. One is supported, but only by a synthetic card. Six are blocked: two for evidence too weak to carry them, one for an expired card, one for a cell below the minimum size, and two that claim the same saving on one cell. One of the weak-evidence claims is also flagged because its vendor card is unsigned, and one FTE-reduction claim is flagged because its demand basis is a PRIOR card. Each row names the evidence that would clear it." src="docs/img/quickstart-verdicts-light.svg">
  </picture>
</p>

<details>
<summary>The eight claims, as text</summary>

Every claim is in FIN-OPS, EU, 2027-Q1; amounts are in FTE. The full walkthrough is [docs/guide/quickstart.md](docs/guide/quickstart.md).

| Cell | Verdict | Why | What would clear it |
| --- | --- | --- | --- |
| reconciliation / lead | Supported only by synthetic cards | its LAB card is live but synthetic | nothing under these demo rules; the production rules (G-12) ask for a measured card |
| pr-review / engineer | Blocked | best live grade is FIELD-OSS | a live LAB or FIELD card of task class `oss.pr-review` |
| triage / agent | Blocked and flagged | best live grade is PRIOR; the vendor's card is unsigned | a live LAB or FIELD card of `ticket.triage`; a signature on the vendor card |
| reconciliation / clerk | Blocked | its LAB card expired on 2026-11-01, leaving no live card | re-measure `recon.faulted` or cite a live card |
| reconciliation / intern | Blocked | the cell is below the minimum cell size | claim on a cell at or above the minimum |
| reconciliation / analyst | Blocked | the manager's claim is saved in this cell too: one saving, two claims | keep one claim on this cell |
| reconciliation / manager | Blocked | as above | keep one claim on this cell |
| reconciliation / senior-analyst | Flagged | an FTE-reduction claim whose demand basis is PRIOR | a FIELD demand basis: the work stream's own volume history |

</details>

## Try it

From a clone, with [uv](https://docs.astral.sh/uv/):

```sh
uv sync --locked
uv run bindline check examples/quickstart/plan.csv --cards examples/quickstart/cards \
  --rules examples/quickstart/rules --as-of 2026-12-01T00:00:00Z --out out
```

Or with Docker, no local Python needed; the container exits with the gate's own code ([install.md](docs/guide/install.md) has the details):

```sh
docker build -t bindline .
mkdir -p out
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/out:/out" bindline
```

Either way, open `out/blocked_claims.html` first. The console prints one line: "blocked", eight findings, and one claim supported only by synthetic cards. The check itself takes a fraction of a second: T4 measured a median of 0.1211 s. <!-- [r:t4-runner-20261203t235237z] -->

## What you get

| Output | What it is |
| --- | --- |
| `blocked_claims.html` | The one-page headline: claimed savings by quarter, BU and claim owner, split into blocked, flagged, supported and supported only by synthetic cards, then each block and what would clear it. Open it first. |
| `blocked_claims.csv` | One line per rule and cited row, with the rule, its citation, the card, grade, expiry, reason and what would clear it. |
| `receipt.json` | The SHA-256 of the plan, every card and rules file, every source file of the gate, and both reports; the as-of date, the run id, the version, and every synthetic card in the folder. |

The exit code tells a script what happened ([run.md](docs/guide/run.md) has a CI step that uses it):

| Exit code | Meaning |
| --- | --- |
| zero | Clean: no block, no flag, no override applied. |
| ten | Flags only, or applied overrides. Read each flag. |
| twenty | At least one block. Do not submit the plan. |
| thirty | Refused: a malformed input stopped the run. Nothing was evaluated and no verdict is written. |
| two | Usage error. |

`bindline view out` turns a run into one static page with every hash checked against the files beside it.

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/how-it-works-dark.svg">
    <img alt="How bindline works. A plan CSV, a folder of evidence cards, a rules folder and an explicit as-of date go into bindline check, which writes blocked_claims.html, blocked_claims.csv and receipt.json and exits with a code a script can read. After the quarter, bindline realized compares each claim with the savings actually realized." src="docs/img/how-it-works-light.svg">
  </picture>
</p>

- **Inputs.** A plan CSV with a closed set of columns (`bindline import` maps an Excel export onto them), a folder of evidence cards, your own rules folder (the gate has no built-in rules; start from `templates/rules/`), and an explicit `--as-of` date.
- **The gate.** Deterministic code: no model, no network, no clock ([design](docs/gate/design.md), ADR-0003). It checks each claim's cards for expiry, grade, task class and signature, and the plan for double counts, totals that do not add up and cells below the minimum size. The same inputs give the same bytes.
- **Evidence.** Every claim cites cards, and each card carries a grade:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/evidence-grades-dark.svg">
    <img alt="The evidence grades, strongest first. FIELD is measured on the organisation's own work. LAB is measured in a controlled run. FIELD-OSS is measured on public open-source work and shows shape, not level. PRIOR is an assumption or a vendor figure. Only a live LAB or FIELD card supports a load-bearing claim." src="docs/img/evidence-grades-light.svg">
  </picture>
</p>

- **Your own cards.** With no cards of your own, every load-bearing claim blocks. The [evidence-card kit](docs/kit/README.md) turns a pilot into a card: a protocol template, a trial log, and `bindline cards measure`, which writes the card; `bindline cards sign` records who vouches for it. `examples/kit` shows it end to end with two synthetic pilots.
- **After the quarter.** `bindline realized` compares each claim with what was actually saved, from an actuals file, and totals claimed against realized by quarter, BU and owner.

The terms, every check and what each does not catch are in [concepts.md](docs/guide/concepts.md).

## Built to be trusted

**Privacy by construction.** The gate reads aggregate cells only: one row per BU, region, work stream and job family in a quarter, holding head counts, never a person. The shipped rules block claims on cells below a minimum size (G-07). It accepts only a closed set of columns, none of which is for a person or a vacancy, and refuses any other. A claim's owner is a role code, never a name. It reads plan files and never connects to a system of record (ADR-0019).

**Receipts.** Every run writes `receipt.json`, which hashes every input, every output and the gate's own source files, so an auditor can check a report against the approved rules and cards. The quickstart's three output files were byte-identical across six runs in two fresh clones, and equal on a second machine (T4). <!-- [r:t4-runner-20261203t235237z] [r:t4-machine-20261205t163250z] -->

**Tests registered before they ran.** The tests and their kill rules, which say in advance what each failure changes, were frozen in a signed git tag over a SHA-256 manifest (`prereg/`). Frozen files are never edited; each change is a signed amendment that records what data had been seen, as A-0006 did when it re-read T4 and re-timed T6(i) after the T1 and T3 results. Every test and check has at least one line in [RESULTS.md](RESULTS.md), pass, fail or cancelled, with the receipt that produced it.

**Checks are not evidence.** The passing runs are checks of the machinery, not proof that the gate works on real plans: T4 shows the quickstart reproduces, and T6(i) shows the gate catches the project's own planted defects, 40 of 40 defect plans with 0 false blocks and 0 false flags. Every committed card is synthetic, and nothing has been piloted. <!-- [r:t6i-20261203t230106z] -->

**Failures published.** T1 and both scored parts of T3 failed. Each failure is published with its numbers and its receipt, and the product changed with it: T1's failure fired kill rule K3, so sizing uses the additive baseline, and no shipped rules set carries the queue checks. The longer account is [WRITEUP.md](WRITEUP.md).

### Why sizing uses the additive baseline

Sizing uses the additive baseline because the capacity model did not beat it on real open-source data: its error was higher on both metrics, though the interval for merges per month includes zero (T1 failed, `RESULTS.md`, ADR-0026). Sizing through a shock is outside the plan, since the transient test failed (ADR-0024).

![T1: the capacity model's error minus the additive baseline's, with intervals; both point differences are above zero, and the merges interval reaches just below it](docs/img/t1-delta-mae.svg) <!-- [r:t1-20261111t131340z] -->

Each dot is the capacity model's error minus the additive baseline's on held-out open-source repositories, with its interval; a pass needed both dots and both whole intervals below zero, and both dots are above it.

## What it does not do

- It is not a layoff calculator, and it makes no decision about a person or a vacancy.
- The gate checks a card's form, dates, grade and task class, and that a signature is present, dated and not in the claim owner's role; it does not check the measurement behind the card, and it never compares a card's measured effect with the size of the claim. A signature is recorded, not authenticated.
- Baseline and headcount are the plan author's own figures, and the caller chooses the as-of date, so either can be moved to get a claim through.
- It cannot tell a claim wrongly shown as supported from a correct one. Humans own the decision.
- It gives no legal assurance.

Each limit, with its source: [docs/guide/limits.md](docs/guide/limits.md).

## Docs

| Read | For |
| --- | --- |
| [Guides](docs/guide/README.md) | every guide, including the model adapter |
| [Quickstart, claim by claim](docs/guide/quickstart.md) | the example's eight claims, `bindline realized`, and your own plan |
| [Concepts](docs/guide/concepts.md) | cells, claims, cards, grades, every check and what it does not catch |
| [Install](docs/guide/install.md) | from a clone, from the wheel offline, or in Docker |
| [Run](docs/guide/run.md) | flags, outputs, `bindline view`, exit codes and a CI step |
| [Evidence-card kit](docs/kit/README.md) | turning a pilot into a card the gate accepts |
| [Limits](docs/guide/limits.md) | what Bindline does not do, each with its source |
| [WRITEUP.md](WRITEUP.md) and [RESULTS.md](RESULTS.md) | what was tested, what failed, and every receipt |
| [Gate design](docs/gate/design.md) | the full specification |
| [Dataset card](examples/sample/DATA_CARD.md) | the synthetic sample plans |

## Status and provenance

Pre-release. This public repository is an export of a private build record; `PROVENANCE.md` says what that means. Every committed card is synthetic (ADR-0034), and so is every example plan, so the quickstart's result says nothing about any real plan. CI's receipts check (`tools/receipts_check.py`) fails on any number in this file that is not a date, an ID or traced to a receipt, which is why some numbers here are spelled out.

To work on the code, run the local loop before every push:

```sh
uv sync --locked && uv run pre-commit run --all-files && uv run pytest
```

Licence: Apache-2.0.

Built on my own time and equipment from public and synthetic data only; it uses no employer data, systems or confidential information, and is not affiliated with or endorsed by any employer.
