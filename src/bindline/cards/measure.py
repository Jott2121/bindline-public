"""`bindline cards measure`: a pilot's trial log to a card (`docs/gate/kit-and-audit.md`, A4).

Inputs: the trial log (`item_id,sampled_at,accepted,reworked,verify_minutes`, one row per sampled
work item), the filled-in protocol, and a header TOML with what the log cannot know. The card's
metrics come from the log alone:

- `success_at_80`: the accepted share of all rows, the kit's definition (accepted with at most 20%
  of the output redone), fixed in the hashed protocol;
- `rework_rate`: the share of all rows not accepted or reworked later, so that the gate's frontier
  adapter, which reads acceptance as 1 minus it (design G-8 item 25), counts every item a reviewer
  did not finally keep;
- the median and 90th-percentile verify minutes, by nearest rank.

Each estimate is k/n rounded half-even to 4 decimals; its Wilson bounds are rounded outward to 4
decimals, clamped to [0, 1] and widened to hold the estimate, so a share of 0 or 1 stays valid and
the same inputs give byte-identical cards. `receipt_hash` and `sampling_protocol_hash` are the
SHA-256 of the log's and the protocol's bytes. Any problem refuses the whole card (exit 2) and
writes nothing; an existing `--out` is never overwritten.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import tomllib
from datetime import datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Decimal
from pathlib import Path
from typing import Any

from bindline.cards import classes
from bindline.cards.classes import Vocabulary
from bindline.cards.text import one_line, say
from bindline.cards.validate import check_text
from bindline.gate.registry import wilson

COLUMNS = ["item_id", "sampled_at", "accepted", "reworked", "verify_minutes"]
ITEM_ID = re.compile(r"^[A-Za-z0-9._:-]{1,64}$", re.ASCII)
INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", re.ASCII)
MINUTES = re.compile(r"^\d{1,6}(\.\d{1,3})?$", re.ASCII)
BREAK = re.compile(r"\r\n|\r|\n")  # the line ends a newline="" reader splits on
MIN_ROWS = 30  # for FIELD and LAB alike (kit design, A4)
HEADER_KEYS = {
    "card_id", "title", "task_class", "owner_role", "grade", "performer", "org_scope",
    "harness_commit", "measured_at", "expires_at", "expiry_events", "is_synthetic", "notes",
}  # fmt: skip
COPIED = (
    "card_id",
    "title",
    "task_class",
    "owner_role",
    "grade",
    "performer",
    "measured_at",
    "expires_at",
)  # header keys copied as they are
PLACE = Decimal("0.0001")
DEFINITION = (
    "success_at_80 is the kit's definition: the reviewer kept the agent's output with at most 20% "
    "of it redone, as the hashed protocol fixes."
)


class Refused(Exception):  # noqa: N818 - the kit's name for the outcome (exit 2)
    """Every problem found, each as `where: reason`."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(f"REFUSE {one_line(p, 600)}" for p in problems))  # (#238 m-2)
        self.problems = problems


def estimate(k: int, n: int) -> dict[str, Any]:
    """k of n as a card `Estimate`, with the rounding the module docstring states."""
    share = (Decimal(k) / Decimal(n)).quantize(PLACE, ROUND_HALF_EVEN)
    low, high = wilson(k / n, n)
    ci_low = min(max(Decimal(repr(low)).quantize(PLACE, ROUND_FLOOR), Decimal(0)), share)
    ci_high = max(min(Decimal(repr(high)).quantize(PLACE, ROUND_CEILING), Decimal(1)), share)
    return {"estimate": float(share), "ci_low": float(ci_low), "ci_high": float(ci_high),
            "n": n, "ci_method": "wilson"}  # fmt: skip


def nearest_rank(values: list[float], p: float) -> float:
    """The nearest-rank `p` quantile of `values` (sorted here)."""
    ordered = sorted(values)
    return ordered[max(1, math.ceil(p * len(ordered))) - 1]


def first_line(last: int, row: dict[Any, Any]) -> int:
    """The file line a record starts on: `last`, the line it ended on, less the line breaks in
    its quoted fields (#194 m-7). Blank lines before it are not counted, as csv skips them."""
    texts = [x for v in row.values() for x in (v if isinstance(v, list) else [v]) if x]
    return last - sum(len(BREAK.findall(x)) for x in texts)


def read_trials(data: bytes, measured_at: str) -> list[dict[str, str]]:
    """The log's rows, or `Refused` listing every bad row."""
    try:
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""))
        header = list(reader.fieldnames or [])
        numbered = [(first_line(reader.line_num, row), row) for row in reader]
    except (UnicodeDecodeError, csv.Error) as exc:
        raise Refused([f"trials: not a readable UTF-8 CSV file ({type(exc).__name__})"]) from None
    if header != COLUMNS:
        raise Refused([f"trials: the header must be exactly {','.join(COLUMNS)}"])
    problems: list[str] = []
    seen: set[str] = set()
    rows = [row for _, row in numbered]
    for line, row in numbered:
        if None in row or None in row.values():
            problems.append(f"trials line {line}: wrong number of fields")
            continue
        problems += [f"trials line {line}: {p}" for p in _row_problems(row, seen, measured_at)]
        seen.add(row["item_id"])
    if len(rows) < MIN_ROWS:
        problems.append(f"trials: {len(rows)} rows; a card needs at least {MIN_ROWS}")
    if problems:
        raise Refused(problems)
    return rows


def _row_problems(row: dict[str, str], seen: set[str], measured_at: str) -> list[str]:
    out = []
    if not ITEM_ID.fullmatch(row["item_id"]):
        out.append(f"item_id {row['item_id']!r} is not 1-64 letters, digits or ._:-")
    elif row["item_id"] in seen:
        out.append(f"item_id {row['item_id']!r} is repeated")
    if not INSTANT.fullmatch(row["sampled_at"]) or not _is_instant(row["sampled_at"]):
        out.append("sampled_at is not YYYY-MM-DDTHH:MM:SSZ")
    elif row["sampled_at"] > measured_at:
        out.append("sampled_at is after the header's measured_at")
    for column in ("accepted", "reworked"):
        if row[column] not in ("Y", "N"):
            out.append(f"{column} is not Y or N")
    if row["reworked"] == "Y" and row["accepted"] == "N":
        out.append("reworked is Y but accepted is N: only an accepted item can be reworked")
    if not MINUTES.fullmatch(row["verify_minutes"]):
        out.append("verify_minutes is not a number of minutes, at least 0")
    return out


def _is_instant(text: str) -> bool:
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return False
    return True


def build(trials: bytes, protocol: bytes, header: dict[str, Any]) -> dict[str, Any]:
    """The card as a JSON-ready dict, or `Refused`."""
    problems = [f"header: {k} is not a header key" for k in sorted(set(header) - HEADER_KEYS)]
    if header.get("grade") not in ("FIELD", "LAB"):
        problems.append("header: grade must be FIELD or LAB")
    wrong = {"FIELD": "harness_commit", "LAB": "org_scope"}.get(str(header.get("grade")))
    if wrong in header:
        problems.append(f"header: {wrong} does not belong on a {header['grade']} card")
    performer = header.get("performer")
    if isinstance(performer, dict) and performer.get("version_status") == "unknown":
        problems.append("header: a version-unknown performer makes the card PRIOR (ADR-0009), "
                        "which clears no claim; record the exact version")  # fmt: skip
    measured_at = header.get("measured_at")
    if not isinstance(measured_at, str) or not INSTANT.fullmatch(measured_at):
        problems.append("header: measured_at must be YYYY-MM-DDTHH:MM:SSZ")
    if not isinstance(header.get("notes", ""), str):  # never str() of a date or list (#194 m-6)
        problems.append("header: notes must be a quoted string")
    if problems:
        raise Refused(problems)
    rows = read_trials(trials, str(measured_at))
    n = len(rows)
    minutes = [float(r["verify_minutes"]) for r in rows]
    median = nearest_rank(minutes, 0.5)
    if median == 0:
        raise Refused(["trials: the median verify time is 0, which no reviewer workload has"])
    kept = sum(r["accepted"] == "Y" for r in rows)
    not_kept = sum(r["accepted"] == "N" or r["reworked"] == "Y" for r in rows)
    if not_kept == n:  # the adapter reads acceptance as 1 - rework_rate (design G-8 item 25)
        raise Refused(["trials: no item was kept, so the rework rate is 1 and the card says "
                       "nothing a plan can use"])  # fmt: skip
    grade = header["grade"]
    provenance = {
        "receipt_hash": "sha256:" + hashlib.sha256(trials).hexdigest(),
        "sampling_protocol_hash": "sha256:" + hashlib.sha256(protocol).hexdigest(),
    }
    tie = "org_scope" if grade == "FIELD" else "harness_commit"
    if tie in header:
        provenance[tie] = header[tie]
    notes = " ".join(x for x in (header.get("notes", "").strip(), DEFINITION) if x)
    return {
        "schema_version": "card/v0",
        **{k: header.get(k) for k in COPIED},
        "expiry_events": header.get("expiry_events", []),
        "provenance": provenance,
        "metrics": {
            "success_at_80": estimate(kept, n),
            "verify_minutes_median": median,
            "verify_minutes_p90": nearest_rank(minutes, 0.9),
            "rework_rate": estimate(not_kept, n),
        },
        "is_synthetic": header.get("is_synthetic"),
        "notes": notes,
    }


def measure(trials: Path, protocol: Path, header: Path, vocab: Vocabulary) -> str:
    """The card's JSON text, checked as `bindline cards validate` would, or `Refused`."""
    raw = []
    for path in (trials, protocol, header):
        try:
            raw.append(path.read_bytes())
        except OSError as exc:
            raise Refused([f"{path}: cannot read ({type(exc).__name__})"]) from None
    try:
        fields = tomllib.loads(raw[2].decode("utf-8-sig"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, RecursionError, ValueError) as exc:
        why = str(exc) if type(exc) in (tomllib.TOMLDecodeError, UnicodeDecodeError) else (
            classes.unreadable(exc))  # fmt: skip
        raise Refused([f"{header}: not a readable UTF-8 TOML header ({why})"]) from None
    if classes.oversized(fields):  # (#235 m-1)
        raise Refused(
            [f"{header}: not a readable UTF-8 TOML header (an integer too large to read)"]
        )
    try:
        text = json.dumps(build(raw[0], raw[1], fields), indent=2, ensure_ascii=False) + "\n"
    except (TypeError, ValueError, RecursionError) as exc:  # a TOML date where a string belongs
        raise Refused(
            [
                f"{header}: every value must be a quoted string, a number, a boolean, "
                f"a list or a table, as the template shows ({exc})"
            ]
        ) from None
    result = check_text(text, vocab)
    if result.card is None:
        raise Refused([f"the finished card: {result.rule}: {result.message}"])
    return text


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("trials", type=Path, help="the trial log CSV")
    parser.add_argument("--protocol", type=Path, required=True, help="the filled-in protocol")
    parser.add_argument("--header", type=Path, required=True, help="the card header TOML")
    parser.add_argument("--task-classes", type=Path, help="the rules folder's task_classes.toml")
    parser.add_argument("--out", type=Path, required=True, help="the card file to write")


def run(trials: Path, protocol: Path, header: Path, task_classes: Path | None, out: Path) -> int:
    """Write the card; return 0, or 2 after listing every problem."""
    try:
        if out.exists() or out.is_symlink():
            raise Refused([f"{out} exists; the kit never overwrites a card"])
        vocab = classes.load(task_classes) if task_classes else Vocabulary()
        text = measure(trials, protocol, header, vocab)
        with out.open("x", encoding="utf-8") as f:
            f.write(text)
    except ValueError as exc:  # an unusable --task-classes
        sys.stdout.write(say(f"REFUSE {exc}"))
        return 2
    except Refused as refused:
        sys.stdout.write(f"{refused}\n")
        return 2
    except OSError as exc:
        sys.stdout.write(say(f"REFUSE cannot write {out} ({type(exc).__name__})"))
        return 2
    sys.stdout.write(say(f"WROTE {out}"))
    return 0
