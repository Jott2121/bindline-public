"""`bindline cards validate`: schema-check card files and report each card's status (plan §3.5).

One line per file: `OK <status> <path>`, or `INVALID <rule-id>: <path>: <message>`. Rule ids are
plan §3.7's, plus two of this module's: `V-00` for a missing field or a wrong type or range that
no numbered rule names, and `PARSE` for a file that cannot be read as JSON. Exit 0 if every file
is schema-valid and, with `--expect-status`, every card has that status; otherwise exit 1. An
unusable `--as-of` or `--task-classes` is an argument error (exit 2). With `--task-classes`, the
cards may use the task classes and owner roles that file declares (A-0006 Change 7, V-15).
"""

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from bindline.cards import classes
from bindline.cards.classes import Vocabulary
from bindline.cards.model import DECLARED, OWNERS, Card, Status, status
from bindline.cards.text import one_line, say

RULE_IN_MESSAGE = re.compile(r"\b(V-\d{2}b?):")
STATUSES: tuple[Status, ...] = ("NOT_YET_VALID", "ACTIVE", "EXPIRED")


@dataclass(frozen=True)
class Result:
    """A file's outcome: the card if it is schema-valid, else the rule it broke."""

    card: Card | None
    rule: str
    message: str


BY_TYPE = {"json_invalid": "PARSE", "extra_forbidden": "V-01", "timezone_aware": "V-05"}
BY_FIELD = {
    ("owner_role", "literal_error"): "V-03",
    ("task_class", "literal_error"): "V-03",
    ("provenance", "string_pattern_mismatch"): "V-04",
}


def _rule(error_type: str, loc: tuple[int | str, ...], message: str) -> str:
    """The rule id for one pydantic error (plan §3.7)."""
    head = str(loc[0]) if loc else ""
    if error_type in BY_TYPE:
        return BY_TYPE[error_type]
    if head == "schema_version" or (
        head in {"card_id", "supersedes"} and error_type == "string_pattern_mismatch"
    ):
        return "V-02"
    if (head, error_type) in BY_FIELD:
        return BY_FIELD[head, error_type]
    found = RULE_IN_MESSAGE.search(message)
    return found[1] if found else "V-00"


def check_text(text: str, vocab: Vocabulary | None = None) -> Result:
    """Validate one card's JSON text, with a deployment's declared task classes and owner roles,
    if any (A-0006 Change 7). The first error, in pydantic's order, names the rule."""
    vocab = vocab or Vocabulary()
    try:
        context = {DECLARED: dict(vocab.classes), OWNERS: vocab.owners}
        card = Card.model_validate_json(text, context=context)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = tuple(first["loc"])
        where = one_line(".".join(str(part) for part in loc), 80) or "card"
        rule = _rule(first["type"], loc, first["msg"])
        return Result(None, rule, f"{where}: {one_line(first['msg'], 500)}")  # each cut (#238 m-4)
    return Result(card, "OK", "")


def as_of_instant(text: str) -> datetime:
    """Parse `--as-of`; a naive instant is refused, because status needs a real instant."""
    try:
        instant = datetime.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"--as-of: not an ISO 8601 instant: {text!r}") from None
    if instant.tzinfo is None:
        raise argparse.ArgumentTypeError(
            "--as-of must be timezone-aware, e.g. 2026-10-25T00:00:00Z"
        )
    return instant


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("files", nargs="+", help="card JSON files")
    parser.add_argument("--as-of", required=True, type=as_of_instant, help="UTC instant, with Z")
    parser.add_argument("--expect-status", choices=STATUSES, help="fail unless every card has it")
    parser.add_argument("--task-classes", type=declared_vocabulary, default=Vocabulary(),
                        metavar="TOML", help="a rules folder's task_classes.toml, whose [classes] "
                        "and [owner_roles] the cards may use")  # fmt: skip


def declared_vocabulary(text: str) -> Vocabulary:
    """Parse `--task-classes`; an unusable file is an argument error."""
    try:
        return classes.load(Path(text))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"--task-classes: {exc}") from None


def run(
    files: Sequence[str],
    as_of: datetime,
    expect: Status | None,
    vocab: Vocabulary | None = None,
) -> int:
    """Validate each file and write one line per file; return the exit code."""
    clean = True
    for name in files:
        try:
            text = Path(name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            sys.stdout.write(say(f"INVALID PARSE: {name}: cannot read ({type(exc).__name__})"))
            clean = False
            continue
        result = check_text(text, vocab)
        if result.card is None:
            sys.stdout.write(
                say(f"INVALID {result.rule}: {name}: {result.message}")
            )  # cut at source
            clean = False
            continue
        found = status(result.card, as_of)
        mismatch = expect is not None and found != expect
        clean = clean and not mismatch
        note = f" (expected {expect})" if mismatch else ""
        sys.stdout.write(say(f"OK {found} {name}{note}"))
    return 0 if clean else 1
