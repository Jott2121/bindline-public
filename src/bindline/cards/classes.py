"""A deployment's own vocabulary: task classes (A-0006 Change 7) and owner roles.

A deployment may declare its own task classes in its rules folder's `task_classes.toml`, in a
`[classes]` table, each with whether its LAB and FIELD cards need a sampling protocol (V-12), and
its own owner roles in an `[owner_roles]` table, each with a definition:

    [classes]
    "ap.invoice-match" = { sampling_protocol = true }

    [owner_roles]
    AP-OPS = "accounts payable operations"

A dotted class name is quoted, or TOML reads it as nested tables. An owner role is a role or
org-unit code, never a person's name, and repeats none of `vocab/owner_role.yaml`; plans, rules
and cards may then name it. The frozen five in
`vocab/task_class.yaml` stay closed: none of them is declared here. A card of a declared class
validates only with the declaration in hand (`model.DECLARED`); it may be LAB, FIELD or PRIOR,
never FIELD-OSS (V-15), and the version-unknown rule (ADR-0009) applies to it as to every card.
No T1-T7 run, card or fixture uses a declared class.
"""

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from bindline.cards.model import CLASS_NAME, FROZEN_CLASSES, FROZEN_OWNERS, OWNER_NAME
from bindline.cards.text import one_line

MAX_CLASSES = 200
MAX_BITS = 64  # no value in a deployment's TOML needs a larger integer (#235 m-1)
MAX_OWNERS = 200


@dataclass(frozen=True)
class Vocabulary:
    """What a rules folder declares beside the frozen lists; empty declares nothing."""

    classes: Mapping[str, bool] = field(default_factory=dict)  # class -> needs a protocol
    owners: frozenset[str] = frozenset()


def parse(table: object) -> tuple[dict[str, bool], list[tuple[str, str]]]:
    """A `[classes]` table's classes, each with whether it needs a sampling protocol, and its
    problems as (key, reason) pairs."""
    if not isinstance(table, dict):
        return {}, [("classes", "must be a table")]
    problems: list[tuple[str, str]] = []
    if len(table) > MAX_CLASSES:
        problems.append(("classes", f"declares more than {MAX_CLASSES} classes"))
    found: dict[str, bool] = {}
    for name, spec in table.items():
        flag = spec.get("sampling_protocol") if isinstance(spec, dict) else None
        if name in FROZEN_CLASSES:
            problems.append((name, "is in vocab/task_class.yaml, so it cannot be declared"))
        elif not re.fullmatch(CLASS_NAME, name):
            problems.append((name, "is not a class name: two to four dotted lowercase words, "
                                   "quoted"))  # fmt: skip
        elif not (isinstance(spec, dict) and set(spec) == {"sampling_protocol"}
                  and isinstance(flag, bool)):  # fmt: skip
            problems.append((name, "needs exactly { sampling_protocol = true } or false"))
        else:
            found[name] = flag
    return found, problems


def parse_owners(table: object) -> tuple[frozenset[str], list[tuple[str, str]]]:
    """An `[owner_roles]` table's roles, and its problems as (key, reason) pairs."""
    if not isinstance(table, dict):
        return frozenset(), [("owner_roles", "must be a table")]
    problems: list[tuple[str, str]] = []
    if len(table) > MAX_OWNERS:
        problems.append(("owner_roles", f"declares more than {MAX_OWNERS} roles"))
    for name, definition in table.items():
        if name in FROZEN_OWNERS:
            problems.append((name, "is in vocab/owner_role.yaml, so it cannot be declared"))
        elif not re.fullmatch(OWNER_NAME, name):
            problems.append((name, "is not a role code: an upper-case letter, then 1-19 upper-case "
                                   "letters, digits or hyphens"))  # fmt: skip
        elif not (isinstance(definition, str) and definition.strip()):
            problems.append((name, "needs a definition, as a non-empty string"))
    return frozenset(table) if not problems else frozenset(), problems


def vocabulary(data: Mapping[str, object]) -> tuple[Vocabulary, list[tuple[str, str]]]:
    """The `[classes]` and `[owner_roles]` tables of a parsed `task_classes.toml`."""
    found, problems = parse(data.get("classes", {}))
    owners, more = parse_owners(data.get("owner_roles", {}))
    return Vocabulary(found, owners), problems + more


def unreadable(exc: BaseException) -> str:
    """Why `tomllib.loads` failed, in words, never Python's own hint (#235 m-4)."""
    if isinstance(exc, RecursionError):
        return "nested too deeply"
    if type(exc) is ValueError:  # exactly: TOMLDecodeError and UnicodeDecodeError subclass it
        return "an integer too large to read"  # (#236 B-1)
    return type(exc).__name__


def oversized(data: object) -> bool:
    """Whether any integer in loaded TOML needs more than `MAX_BITS` bits. A hex integer has no
    digit limit when read, and printing one past 4300 decimal digits raises (#235 m-1)."""
    stack = [data]
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            stack.extend(value.values())
        elif isinstance(value, list):
            stack.extend(value)
        elif isinstance(value, int) and value.bit_length() > MAX_BITS:
            return True
    return False


def load(path: Path) -> Vocabulary:
    """A `task_classes.toml`'s declarations, for `bindline cards validate`; a file without the
    tables declares nothing. Raises ValueError naming every problem."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (
        OSError,
        UnicodeDecodeError,
        tomllib.TOMLDecodeError,
        RecursionError,
        ValueError,
    ) as exc:
        raise ValueError(
            f"{one_line(str(path), 200)}: cannot read as TOML ({unreadable(exc)})"
        ) from None
    if oversized(data):
        raise ValueError(
            f"{one_line(str(path), 200)}: cannot read as TOML (an integer too large to read)"
        )
    found, problems = vocabulary(data)
    if problems:
        name = one_line(path.name, 200)
        joined = "; ".join(
            f"{one_line(key, 80)}: {one_line(reason, 500)}" for key, reason in problems
        )
        raise ValueError(f"{name}: {one_line(joined, 2000)}")  # escaped (#239 B-1), bounded (n-1)
    return found
