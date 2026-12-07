# Run

This guide runs `bindline check` on your own plan, cards and rules. Install first: [install.md](install.md).

## Inputs

`bindline check` takes one plan and two folders.

- The plan is a CSV with the gate's closed set of columns. None is for a person or a vacancy. If your plan is in a workbook, [quickstart.md](quickstart.md), "Try your own plan", shows how to map it onto those columns with `bindline import` and `templates/plan-map.toml`.
- The card folder holds your evidence cards and one `events.csv`. A sample is in `examples/quickstart/cards`.
- The rules folder holds one or more `*.toml` rule files at the top of the rules folder, for example `<owner>.toml`, and `task_classes.toml`. Start from `templates/rules/`, which carries every check except the queue checks G-04 and G-08 ([concepts.md](concepts.md)). The rules folder is yours: the gate has no built-in rules.

The schemas are in `docs/gate/design.md`. Cards come from the evidence-card kit in `docs/kit/README.md`.

## The command

```sh
uv run bindline check PLAN.csv --cards CARDS --rules RULES --as-of 2026-12-01T00:00:00Z --out out
```

The flags, from `bindline check --help`:

| Flag | Meaning |
|---|---|
| `plan` (positional) | The plan CSV. |
| `--cards CARDS` | The card folder, with its `events.csv`. |
| `--rules RULES` | The rules folder. |
| `--as-of AS_OF` | The date the check is made for, written `YYYY-MM-DDTHH:MM:SSZ`. Any other form is a usage error. |
| `--out OUT` | The folder the outputs are written to. |

All four options are required. `--out` must not sit inside `--cards` or `--rules`, and it must be writable. Either mistake is a usage error (`docs/gate/design.md`, G-4).

You choose `--as-of`. The gate cannot tell a true date from a chosen one, so a caller who moves it earlier removes an expired-card block (`WRITEUP.md`, R-9). Record the date you used. It is in the receipt.

## Outputs

The run writes these files into `--out`:

- `blocked_claims.html`: the one-page headline. Open it first. It gives totals by quarter, BU and owner, then each block and the evidence that would clear it.
- `blocked_claims.csv`: one line per BLOCK or FLAG and cited row. Each line names its rule, citation, card, grade, expiry, reason and what would clear it.
- `receipt.json`: the SHA-256 of every input and output, the as-of date, the run id, the version, and the ids of every synthetic card in the card folder.
- `overridden_claims.csv`, only when the rules folder has an `overrides.toml`.

The same inputs give the same bytes. The console prints one closing line: the status (`blocked` or `flagged`, or "no findings"), the number of findings, and the output folder.

## Read a run as one page

`bindline view` turns a run's output folder into one static page, `view.html`, beside the run:

```sh
uv run bindline view out
uv run bindline view out --page /path/to/view.html
```

The page shows the headline counts, the totals table by quarter, BU and owner, every cited claim with its verdict and what would clear it, each cited card with its grade and expiry, and every hash in the receipt. It counts claims by the gate's own rule (the one the headline uses), so a BU total, the saved-in cell of a cell-size finding and a line with no row are not counted as claims: they are listed in their own section. It checks the output hashes against the files beside it, and warns on the page if one does not match. A Capacity Bridge, if the folder has one, is shown as a table.

The page has no script, no link and no network reference. It writes only the page, and `bindline check` never writes it. `bindline check` does not remove an old `view.html`, so run `bindline view` again after every `check` into the same folder, or use a new `--out`. A `--page` that names a run file or a symlink is refused with exit 41, and nothing is written.

`view` exit codes: 0 page written, 40 the folder is not a complete, readable gate run (nothing written), 41 the page cannot be written there, or `--page` names a run file or a symlink, 2 usage error. These avoid the meanings of `check`'s codes.

## Exit codes

From `docs/gate/design.md`, G-4:

| Code | Meaning | What to do |
|---|---|---|
| 0 | No BLOCK, no FLAG, and no override applied. | Nothing to clear. |
| 10 | FLAGs, or applied overrides, only. | The plan passes with flags. Read each flag and its "to clear" line. |
| 20 | At least one BLOCK. | Do not submit the plan. Clear each block or cut the claim. |
| 30 | Refusal. A malformed input stopped the run. | Fix the named row and column. The gate evaluated nothing, and no verdict is written. |
| 2 | Usage error. | Fix the command line. |
| 3 | Reserved for the runner guard in `prereg/COMMON.md` §2. | Not used in normal runs. |

Refusal fails closed. One malformed input gives exit 30 and no verdict lines at all.

## A CI step

This is a generic shell step, not a workflow file. It runs the check and maps the exit code to a result. It treats 10 as a pass with flags, and 20 and 30 as failures. Adapt the paths. Put it in whatever CI you use.

```sh
#!/bin/sh
# Gate check for a workforce plan. Exit 10 (flags only) passes with a note.
set +e
uv run bindline check plan/plan.csv \
  --cards plan/cards --rules plan/rules \
  --as-of "$AS_OF" --out gate-out
code=$?
set -e

case "$code" in
  0)
    echo "gate: clean"
    ;;
  10)
    echo "gate: passed with flags. Read gate-out/blocked_claims.html before submitting."
    ;;
  20)
    echo "gate: BLOCKED. See gate-out/blocked_claims.html." >&2
    exit 1
    ;;
  30)
    echo "gate: REFUSED. An input is malformed. See the console output above." >&2
    exit 1
    ;;
  *)
    echo "gate: unexpected exit code $code" >&2
    exit 1
    ;;
esac
```

Notes:

- Set `AS_OF` to the date the plan is checked for, in `YYYY-MM-DDTHH:MM:SSZ` form. Fix it in the step so that a rerun gives the same result.
- Keep `gate-out` as a build artifact. `receipt.json` lets an auditor check the hashes against the approved rules and cards.
- Treating 10 as a pass is a choice about your process. A flag is a finding. Someone should read it.
- The step covers any other code (2, 3, or one the shell adds) as a failure.
