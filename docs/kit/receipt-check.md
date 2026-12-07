# Checking a gate receipt by hand

Every `bindline check` run that is not refused writes `receipt.json` beside its report. The receipt
holds the SHA-256 of every input and output. This page shows how to check those hashes with tools
every machine already has, and how to confirm a report by running the gate again. Read "What a
match does and does not prove" before relying on either.

## What the receipt holds

| Key | What it is |
| --- | --- |
| `inputs` | the SHA-256 of each input: `plan (canonical)`, then `cards/<file>` for each card and `events.csv`, then `rules/<file>` for every file in the rules folder and its subfolders, fixtures included, except hidden files and folders (names starting with a dot) |
| `outputs` | the SHA-256 of each report file the run wrote: always `blocked_claims.csv` and `blocked_claims.html` |
| `gate_source` | the SHA-256 of each source file of the gate that ran; compare it with the source you trust, since nothing on this page checks it |
| `as_of` | the instant the run judged, like `2026-12-01T00:00:00Z` |
| `run_id` | the SHA-256 of the inputs and `as_of` together; every line of the report cites it |
| `previous` | the SHA-256 of the receipt this one replaced in the same output folder, or null, so a chain of runs can be followed back |

Every hash is lowercase hexadecimal.

## Check one file

Any input or output except the plan is hashed exactly as it sits on disk:

| System | Command |
| --- | --- |
| Linux | `sha256sum cards/C-0101.json` |
| macOS | `shasum -a 256 cards/C-0101.json` |
| Windows (PowerShell) | `Get-FileHash cards\C-0101.json -Algorithm SHA256` (it prints upper case; compare ignoring case) |

The result must equal the receipt's `inputs["cards/C-0101.json"]`.

## The plan is hashed in canonical form

The plan's hash ignores row order and line endings, so re-sorting a spreadsheet does not change it.
It is formed like this:
1. Read the file as UTF-8, dropping a leading byte-order mark.
2. Turn CRLF and CR line endings into LF.
3. Drop trailing blank lines.
4. Keep the header line first and sort the other lines.
5. End with one LF.

A blank line inside the file, or a re-quoted cell, does change the hash. On Linux, for a plan with
LF endings, no byte-order mark and no trailing blank lines:

```sh
{ head -n 1 plan.csv; tail -n +2 plan.csv | LC_ALL=C sort; } | sha256sum
```

On macOS, end the line with `shasum -a 256` instead. `LC_ALL=C` makes `sort` compare bytes, as
bindline does. For any other plan, use the script below.

## Check everything at once

This script uses only Python's standard library, not bindline. It recomputes every input and
output hash and the `run_id`, checks that both report files cite that `run_id`, then prints
`MATCH` or each `MISMATCH`:

```python
import csv, hashlib, io, json, sys
from pathlib import Path

plan, cards, rules, out = (Path(a) for a in sys.argv[1:5])
digest = lambda data: hashlib.sha256(data).hexdigest()
receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))

text = plan.read_bytes().decode("utf-8-sig", "surrogateescape")
lines = text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n").split("\n")
canonical = "\n".join([lines[0], *sorted(lines[1:])]) + "\n"
found = {"plan (canonical)": digest(canonical.encode("utf-8", "surrogateescape"))}
for path in [*sorted(cards.glob("*.json")), cards / "events.csv"]:
    found["cards/" + path.relative_to(cards).as_posix()] = digest(path.read_bytes())
for path in sorted(rules.rglob("*")):
    if path.is_file() and not any(p.startswith(".") for p in path.relative_to(rules).parts):
        found["rules/" + path.relative_to(rules).as_posix()] = digest(path.read_bytes())

bad = [k for k in sorted({*found, *receipt["inputs"]}) if found.get(k) != receipt["inputs"].get(k)]
outputs = {"blocked_claims.csv", "blocked_claims.html", *receipt["outputs"]}
for name in sorted(outputs):
    path = out / name
    if not path.is_file() or digest(path.read_bytes()) != receipt["outputs"].get(name):
        bad.append(name)
run_id = digest(json.dumps([found, receipt["as_of"]], sort_keys=True).encode())
bad += [] if run_id == receipt["run_id"] else ["run_id"]
if "blocked_claims.csv" not in bad:
    table = (out / "blocked_claims.csv").read_text(encoding="utf-8")
    if any(row[-1] != run_id for row in list(csv.reader(io.StringIO(table, newline="")))[1:]):
        bad.append("blocked_claims.csv run_id column")
if "blocked_claims.html" not in bad:
    if f"Run {run_id}." not in (out / "blocked_claims.html").read_text(encoding="utf-8"):
        bad.append("blocked_claims.html run_id")
print("MATCH" if not bad else "\n".join(f"MISMATCH {k}" for k in bad))
sys.exit(1 if bad else 0)
```

Save it as `check_receipt.py` and run it with the plan, the card folder, the rules folder and the
output folder the gate was given:

```sh
python3 check_receipt.py plan.csv cards rules out
```

On Windows, run `py check_receipt.py plan.csv cards rules out`.

A `MISMATCH` on an input means that file differs from what the receipt recorded. On an output,
the report differs from the receipt, or is missing. On `run_id`, the receipt does not belong to
these inputs. Any of them means the report cannot be relied on as the record of that run.

## What a match does and does not prove

The receipt is not signed. A match proves only that these files agree with this receipt. Someone
who edits a report can also edit its hash in `receipt.json`, and the script would still print
`MATCH`. So a match is worth what the receipt's own custody is worth: take the receipt from a copy
you trust, such as one filed or sent when the run was made, not from the folder you are checking.

The stronger check needs no trusted receipt. The gate is deterministic, so run it again on the same
inputs, with the same `--as-of`, into an empty folder:

```sh
uv run bindline check plan.csv --cards cards --rules rules --as-of 2026-12-01T00:00:00Z --out recheck
```

`recheck/blocked_claims.csv` and `recheck/blocked_claims.html` must then be byte-identical to the
report under review (`cmp`, or `fc /b` on Windows), with the same `run_id`. That proves the report
is what this version of the gate makes from these inputs. Which version ran is in `gate_source`;
compare it with the source you trust.

Neither check proves that a card's pilot was run well, or that its signer is who they claim to be.
That is what the card's protocol, its signature and your own review are for.
