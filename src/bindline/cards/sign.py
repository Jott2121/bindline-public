"""`bindline cards sign`: record who vouches for a card (`docs/gate/kit-and-audit.md`, B1).

It adds `signed_by` (the signer's staff identifier, an owner role and the instant) to a valid,
unsigned card. It writes the card back as two-space JSON in its own key order, so a card in that
form, as `cards measure` writes it, changes only by `signed_by`; another layout is normalized. A
signature is an attestation the organization's own process stands behind: bindline records it,
it does not authenticate the signer. The card's new hash shows in the next gate receipt, so a
later edit is visible. Any problem refuses (exit 2) and leaves the card as it was; a card that is
a symbolic link is refused.
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from bindline.cards import classes
from bindline.cards.classes import Vocabulary
from bindline.cards.text import say
from bindline.cards.validate import check_text

INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", re.ASCII)
SIGNER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@+-]{0,79}$", re.ASCII)


class Refused(Exception):  # noqa: N818 - the kit's name for the outcome (exit 2)
    pass


def signed(text: str, signer: str, role: str, at: str, vocab: Vocabulary) -> str:
    """The card's JSON text with `signed_by` added, or `Refused`."""
    before = check_text(text, vocab)
    if before.card is None:
        raise Refused(f"the card is not valid: {before.rule}: {before.message}")
    if before.card.signed_by is not None:
        raise Refused(f"the card is already signed by {before.card.signed_by.signer}")
    if not SIGNER.fullmatch(signer):
        raise Refused("--signer must be a staff identifier, 1 to 80 letters, digits or ._@+-, "
                      "with no spaces: use your organization's staff ID, not a name")  # fmt: skip
    if not INSTANT.fullmatch(at) or not _is_instant(at):
        raise Refused(f"--at must be a UTC instant like 2026-11-03T09:00:00Z, not {at!r}")
    doc = json.loads(text)
    doc["signed_by"] = {"signer": signer, "role": role, "signed_at": at}
    out = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    after = check_text(out, vocab)
    if after.card is None:
        raise Refused(f"the signed card would not be valid: {after.rule}: {after.message}")
    return out


def _is_instant(text: str) -> bool:
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return False
    return True


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("card", type=Path, help="the card JSON file, changed in place")
    parser.add_argument("--signer", required=True, help="the signer's staff identifier")
    parser.add_argument("--role", required=True, help="the signer's owner role")
    parser.add_argument("--at", required=True, help="when it was signed, UTC, ending in Z")
    parser.add_argument("--task-classes", type=Path, help="the rules folder's task_classes.toml")


def run(card: Path, signer: str, role: str, at: str, task_classes: Path | None) -> int:
    """Sign the card in place; return 0, or 2 with the reason."""
    try:
        if card.is_symlink():
            raise Refused("the card is a symbolic link; sign the file it points to")
        vocab = classes.load(task_classes) if task_classes else Vocabulary()
        text = signed(card.read_text(encoding="utf-8"), signer, role, at, vocab)
        tmp = card.with_name(f".{card.name}.sign.tmp")
        if tmp.exists() or tmp.is_symlink():
            raise Refused(f"{tmp.name} is left from an earlier attempt; check it and remove it")
        created = False
        try:
            with tmp.open("x", encoding="utf-8") as f:  # never over another file
                created = True
                f.write(text)
            tmp.replace(card)
            created = False
        finally:
            if created:
                tmp.unlink(missing_ok=True)  # only the file this run made; a failure leaves none
    except (Refused, ValueError) as exc:
        sys.stdout.write(say(f"REFUSE {card}: {exc}"))
        return 2
    except (OSError, UnicodeDecodeError) as exc:
        sys.stdout.write(say(f"REFUSE {card}: cannot read or write ({type(exc).__name__})"))
        return 2
    sys.stdout.write(say(f"SIGNED {card}"))
    return 0
