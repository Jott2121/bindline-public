"""T2's prompt: the one system prompt and each item's user message (T2G-F7, reading R3).

`system()` is `tools/t2/prompt/system.txt`, the same for both families and all five models (line
79); it has no slots and states both answer formats. `user(item)` renders an item's user message
from its generator output bytes. It shows a `recon.faulted` item's two record sets, and a
`testgen.mutant` item's original function and name. It never renders the reference, the planted
fault, the mutant, the site, the operator or the witness. Both files change only on development
items (line 73, void 2), and their SHA-256 values are quoted with the adjudicators' (T2G-F7).
"""

import json
from pathlib import Path

SYSTEM = Path(__file__).parent / "prompt" / "system.txt"
HEADER = "id,date,account,amount"


def system() -> str:
    return SYSTEM.read_text(encoding="utf-8")


def user(item: bytes) -> str:
    """The user message for one item; never any field beyond those the task needs."""
    obj = json.loads(item)
    family = obj.get("family")
    if family == "recon.faulted":
        a = "\n".join([HEADER, *obj["set_a"]])
        b = "\n".join([HEADER, *obj["set_b"]])
        return (
            "Task kind 1: name the planted fault.\n\n"
            f"Set A:\n```csv\n{a}\n```\n\nSet B:\n```csv\n{b}\n```\n"
        )
    if family == "testgen.mutant":
        return (
            "Task kind 2: write tests that catch a planted change.\n\n"
            f"Function name: {obj['name']}\n\n```python\n{obj['original']}```\n"
        )
    raise ValueError("unknown item family")
