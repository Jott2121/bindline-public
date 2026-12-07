"""Canonical JSON and content hash of a card (plan §3.4).

Sorted keys, separators `,` and `:`, UTF-8, instants as `YYYY-MM-DDTHH:MM:SSZ`. Floats use
Python's `json.dumps` repr: reproducible across the CPython versions used here, not a
cross-language canonical form.
"""

import hashlib
import json

from bindline.cards.model import Card


def canonical_json(card: Card) -> bytes:
    """The card's canonical JSON bytes."""
    body = json.dumps(
        card.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return body.encode("utf-8")


def content_hash(card: Card) -> str:
    """`sha256:<hex>` of the canonical JSON; receipts and the gate cite this hash."""
    return "sha256:" + hashlib.sha256(canonical_json(card)).hexdigest()
