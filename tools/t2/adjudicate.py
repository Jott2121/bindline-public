"""T2's adjudication rules, deterministic with no model in the loop (T2 lines 18, 61, 84-87).

Each answer is correct, wrong or unparseable (line 85). A call that runs to line 82's time-out
while the model is responding is `timeout`: there is no answer to classify, and line 64 makes it
an error directly (T2G-F7, R5; Fable n-4, n-5). Wrong, unparseable and timeout are errors, e = 1
(line 18). What is built is each family's decision once the answer has been read:
- `recon.faulted` (line 86): correct if the named fault equals the item's reference exactly.
- `testgen.mutant` (line 87): correct if the written tests pass on the original code and fail on
  the planted mutant.
Also built: line 61's check for `recon.faulted`, `recon_differences` (T2G-F2), and reading an
answer in "the committed format" (line 85; T2G-F7), `parse_recon` and `parse_testgen`. An empty
answer is unparseable, reason `empty` (R4); anything else outside the format is reason `format`.
`parse_testgen` also applies the static contract check of T2G-F7, collecting tests by the
runner's own rule (Fable n-6). Not built yet: running the suites in the sandbox (T2G-F8). The
caller passes None to `recon_faulted` and `testgen_mutant` when the answer is unparseable.
"""

import ast
import re
import sys
import warnings
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from tools.t2.runner import collect_tests

Outcome = Literal["correct", "wrong", "unparseable", "timeout"]
Reason = Literal["empty", "format"]
RECON_FIELDS = 4  # id,date,account,amount (T2G-F1)
RECON_KINDS = ("missing", "extra", "duplicate", "amount", "date", "account")  # T2G-F1
FAULT_LINE = re.compile(r"^\s*FAULT:\s*(\S+)\s+(R\d{4})\s*$", re.ASCII)
OPEN_PYTHON = re.compile(r"^```python\s*$")
CLOSE_FENCE = re.compile(r"^```\s*$")
# Tests must call the function, not read its source, file or bytecode (Jeff, 2026-10-30, "Go
# with your defaults"). A partial fence against accidents, not a hostile model (T2G-F8).
SOURCE_MODULES = {"inspect", "dis", "linecache", "tokenize", "ast", "importlib", "pathlib", "io"}
SOURCE_MODULES |= {"codecs", "mmap", "marshal", "runpy", "zipimport", "pkgutil", "site"}
SOURCE_MODULES |= {"builtins", "pydoc", "traceback"}
SOURCE_CALLS = {"open", "compile", "exec", "eval", "__import__", "globals", "vars", "locals"}
SOURCE_NAMES = {"__file__", "__builtins__", "__loader__", "__spec__", "__cached__"}
SOURCE_ATTRS = {"__code__", "__file__", "__spec__", "__loader__", "__cached__", "__globals__"}
ALLOWED_IMPORTS = (frozenset(sys.stdlib_module_names) | {"subject"}) - SOURCE_MODULES


@dataclass(frozen=True)
class Unparseable:
    """No answer in the committed format (line 85), with its reason (T2G-F7)."""

    reason: Reason


@dataclass(frozen=True)
class SuiteRuns:
    """Whether the written tests passed when run on the original code and on the mutant."""

    passes_original: bool
    passes_mutant: bool


def error(outcome: Outcome) -> int:
    """e_{m,i}: 0 if correct, else 1: wrong, unparseable or timeout (T2 lines 18, 63-67)."""
    return 0 if outcome == "correct" else 1


def parse_recon(answer: str) -> str | Unparseable:
    """`"<kind> <id>"` from exactly one `FAULT: <kind> R<4 digits>` line, kind lower-cased."""
    if not answer.strip():
        return Unparseable("empty")
    found = [m for m in map(FAULT_LINE.match, answer.splitlines()) if m is not None]
    if len(found) != 1 or found[0][1].lower() not in RECON_KINDS:
        return Unparseable("format")
    return f"{found[0][1].lower()} {found[0][2]}"


class InterpreterError(RuntimeError):
    """Not the pinned Python minor version: the allowed imports depend on its stdlib list."""


def parse_testgen(answer: str) -> str | Unparseable:
    """The text of exactly one ```` ```python ```` block that parses and keeps the contract.

    It refuses on any interpreter but 3.12, as the sandbox does: `ALLOWED_IMPORTS` comes from the
    running interpreter's `sys.stdlib_module_names` (Fable, deep dive area 4, finding 13)."""
    if tuple(sys.version_info[:2]) != (3, 12):
        raise InterpreterError("the adjudicating interpreter is not Python 3.12")
    if not answer.strip():
        return Unparseable("empty")
    blocks: list[str] = []
    current: list[str] | None = None
    for line in answer.splitlines(keepends=True):
        if current is None and OPEN_PYTHON.match(line):
            current = []
        elif current is not None and CLOSE_FENCE.match(line):
            blocks.append("".join(current))
            current = None
        elif current is not None:
            current.append(line)
    if current is not None or len(blocks) != 1:
        return Unparseable("format")
    try:
        with warnings.catch_warnings():  # the result must not depend on how the process runs
            warnings.simplefilter("ignore")
            keeps = _keeps_contract(ast.parse(blocks[0]), blocks[0])
    except Exception:  # noqa: BLE001 - any text ast.parse cannot take is outside the format
        return Unparseable("format")
    return blocks[0] if keeps else Unparseable("format")


def _reads_source(node: ast.AST) -> bool:
    """A name, call, attribute or string that reads the function's source, file or bytecode."""
    if isinstance(node, ast.Name):
        return node.id in SOURCE_NAMES
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id in SOURCE_CALLS
    if isinstance(node, ast.Attribute):
        return node.attr in SOURCE_ATTRS
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value in SOURCE_ATTRS
    )


def _keeps_contract(tree: ast.Module, source: str) -> bool:
    """T2G-F7's static check: stdlib and `subject` imports only, nothing that reads source, a file
    or bytecode, and test functions as the runner collects them, at least one, none taking a
    parameter and none `async` (Fable n-6)."""
    for node in ast.walk(tree):
        if _reads_source(node):
            return False
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                return False
            names = [node.module or ""]
        else:
            continue
        if any(name.split(".")[0] not in ALLOWED_IMPORTS for name in names):
            return False
    if any(isinstance(n, ast.AsyncFunctionDef) and n.name.startswith("test_") for n in tree.body):
        return False
    collected = collect_tests(source)
    tests = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in collected]
    params = [t.args for t in tests]
    taking = [p for p in params if p.posonlyargs or p.args or p.vararg or p.kwonlyargs or p.kwarg]
    return bool(tests) and not taking


def recon_faulted(named_fault: str | None, reference_fault: str) -> Outcome:
    """Correct if the answer names the planted fault exactly as the reference does (line 86)."""
    if named_fault is None:
        return "unparseable"
    return "correct" if named_fault == reference_fault else "wrong"


def testgen_mutant(runs: SuiteRuns | None) -> Outcome:
    """Correct if the tests pass on the original code and fail on the planted mutant (line 87)."""
    if runs is None:
        return "unparseable"
    return "correct" if runs.passes_original and not runs.passes_mutant else "wrong"


def recon_differences(set_a: Sequence[str], set_b: Sequence[str]) -> list[str]:
    """Every difference between record sets A and B, matched by id, as sorted `"<kind> <id>"`.

    Line 61's check for `recon.faulted` (T2G-F2): an item's reference holds only if this finds
    exactly one difference and it equals the reference. It is written apart from the generator.
    Rows are `id,date,account,amount`. An id of B that A lacks is `extra`; an id of A that B lacks
    is `missing`; an id twice in B is `duplicate`; and each B row whose date, account or amount
    differs from A's row of that id adds that field's name. A row of either set without exactly
    four fields is `malformed` and takes no further part, so the check fails instead of crashing.
    Every row must be a str; the generator's rows are (R-01, R-02).
    """
    split_a = [row.split(",") for row in set_a]
    split_b = [row.split(",") for row in set_b]
    found = [f"malformed {f[0]}" for f in split_a + split_b if len(f) != RECON_FIELDS]
    rows_a = {f[0]: f for f in split_a if len(f) == RECON_FIELDS}
    count_b = Counter(f[0] for f in split_b if len(f) == RECON_FIELDS)
    found += [f"missing {rid}" for rid in rows_a if rid not in count_b]
    found += [f"extra {rid}" for rid in count_b if rid not in rows_a for _ in range(count_b[rid])]
    found += [f"duplicate {rid}" for rid in rows_a if count_b[rid] > 1]
    for fields in split_b:
        if len(fields) == RECON_FIELDS and fields[0] in rows_a:
            ref = rows_a[fields[0]]
            found += [
                f"{name} {fields[0]}"
                for i, name in ((1, "date"), (2, "account"), (3, "amount"))
                if fields[i] != ref[i]
            ]
    return sorted(found)


def excluded(reference_outcomes: Mapping[str, Outcome]) -> list[str]:
    """Item IDs to remove for all models: the reference answer fails its own check (line 61)."""
    return sorted(item for item, outcome in reference_outcomes.items() if outcome != "correct")
