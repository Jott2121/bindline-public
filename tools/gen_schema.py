"""Write `schemas/card.v0.schema.json` from the card model (plan §3.5). `--check` exits 1 on drift.

The pydantic model is the single source in v0. The cross-field rules are validators and do not
export to JSON Schema, so the schema's description names them as validator-only. Exit 0 ok,
1 drift.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from bindline.cards.model import Card

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "schemas" / "card.v0.schema.json"
DESCRIPTION = (
    "Agent Capacity Card, schema v0 (Draft 2020-12), generated from "
    "src/bindline/cards/model.py by tools/gen_schema.py; do not edit by hand. "
    "Field-level rules V-01 to V-05 are in this schema. The cross-field rules are "
    "validator-only and are checked by `bindline cards validate`, not here: V-05b zero "
    "microseconds; V-06 expires_at after measured_at; V-07 horizon by grade; V-08 provenance "
    "by grade; V-09 FIELD-OSS carries shape only; V-10 LAB success_at_80 with n >= 30, "
    "ordered intervals, p90 >= median; V-11 version null exactly when unknown; V-11b hosted "
    "and population version forms (ADR-0009); V-12 sampling protocol by task class; V-13 no "
    "self-supersession; V-15 a deployment task class is never FIELD-OSS; V-16 signed_by is not "
    "before measured_at and names a known owner role; V-17 a card that is not synthetic carries "
    "no placeholder receipt_hash, sampling_protocol_hash or harness_commit. A task_class that "
    "matches the pattern but is not one of the five frozen classes is valid only when the rules "
    "folder's task_classes.toml declares it (V-03, A-0006 Change 7), and the same holds for an "
    "owner_role outside the eight in vocab/owner_role.yaml."
)


def render() -> str:
    """The schema file's exact text."""
    schema = Card.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["description"] = DESCRIPTION
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gen_schema.py", description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if the file would change")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != text:
            sys.stderr.write(f"schema: {OUT.relative_to(REPO)} is out of date; run gen_schema.py\n")
            return 1
        sys.stdout.write("schema: up to date\n")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    sys.stdout.write(f"schema: wrote {OUT.relative_to(REPO)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
