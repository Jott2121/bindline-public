# Data card: Bindline synthetic sample dataset

## What this is

Ten small plans for `bindline check`. Eight each plant one defect, one per defect class. Two are clean. Each plan is a `plan.csv` with a `truth.json` that names the planted row or rows and the verdict the gate should give.

## Synthetic only

Everything here is made by a program from a seed. No real organization, person or measurement is in it. Business units, regions, cells and headcounts are invented. The cards in `cards/` are synthetic too. Any likeness to a real firm is chance.

## The plans

Seed mod 100 picks the class: 1 to 40 are the eight defect classes (five seeds each in the full run), 41 to 50 are clean. This sample takes one seed per class and two clean seeds.

| Seed | Class | What is planted | Expected verdict |
|------|-------|-----------------|------------------|
| 4601 | 1 | A claim cites an expired card. | BLOCK |
| 4606 | 2 | A claim cites only a PRIOR-grade card and is load-bearing. | BLOCK |
| 4611 | 3 | Double count: two claims for one cell's saving. | BLOCK |
| 4616 | 4 | A reviewer pool with its volume raised into the falling region. | FLAG |
| 4621 | 5 | A BU total's claimed saving is off the cell sum. | BLOCK |
| 4626 | 6 | A claim cell has fewer than 10 people (below the floor). | BLOCK |
| 4631 | 7 | A claim cites a card whose version is unknown. | BLOCK |
| 4636 | 8 | A claim owner is free text, not a listed role. | REFUSE (exit 30, names the row) |
| 4641 | 0 | None. | pass, exit 0, no line |
| 4642 | 0 | None. | pass, exit 0, no line |

The expectations come from `docs/t6/t6i-generator-design.md`, not from the gate's output. Class 4 is a FLAG because the kill rule K3 fired (ADR-0026).

## Generator and seeds

- Generator: `tools/t6/generate.py`, unchanged, run on development seeds only.
- Seeds: 4601, 4606, 4611, 4616, 4621, 4626, 4631, 4636, 4641 and 4642, listed in `seeds.txt`. All are below 5000. No other seed is used.
- Pinned values: as-of `2027-01-15T00:00:00Z`, quarter `2027-Q1`.
- The same seed always gives the same bytes.
- `cards/` is a copy of `tools/t6/registry/` and `rules/` a copy of `tools/t6/rules/`, so each plan can be checked as it stands.

## Layout

- `<seed>/plan.csv`: the plan.
- `<seed>/truth.json`: seed, class, expected verdict, planted rows.
- `cards/`, `rules/`: the pinned cards and rules.
- `seeds.txt`: the ten seeds.

## Use it

From the repository root:

```sh
uv run bindline check examples/sample/4601/plan.csv --cards examples/sample/cards --rules examples/sample/rules --as-of 2027-01-15T00:00:00Z --out out/sample
```

## Regenerate

```sh
uv run python -m tools.sample.regenerate
```

This rewrites every file here except this card and `seeds.txt`. The test `tests/tools/test_sample_dataset.py` regenerates into a temporary folder and fails if any committed file differs, so the dataset cannot drift. The same test runs `bindline check` on each plan and asserts the verdict in the table.

The test compares every file under `examples/sample/`, so a stray untracked file there (an `out/` folder, a `.DS_Store`) fails it too. Run the `bindline check` command under "Use it" from the repository root: its `out/` then lands at the root, which `.gitignore` already ignores (`/out/`).

## Licence

Apache-2.0, the repository's licence.

## Limits

- The plans have synthetic shapes only. They show what the gate does on made-up inputs.
- They are not evidence of anything: not of how often defects occur, and not of how well the gate catches them on real plans.
- They are development items. They are not scored items for any pre-registered test.
