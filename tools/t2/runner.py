"""T2's test runner (docs/t2/generator-design.md, T2G-F8). Standard library only.

It is copied into each suite's temporary directory and run there as `python -P -s -S runner.py`,
next to `subject.py` (the original or the mutant) and `answer_tests.py` (the model's block, byte
for byte). It collects the tests by one rule, `collect_tests`, which the adjudicator's static check
also uses (Fable n-6): the module-level `def test_*` functions, in source order. It imports the
module, calls `random.seed(0)` before each test and calls it with no arguments. A test passes if it
returns without raising. The last line is `ok <n>`, and the exit code 0, only if n >= 1 and every
test passed, unless a test ends or replaces the process itself. A failure prints the test's
name, or "import", and the exception's type, never a value. The verdict goes straight to file
descriptor 1 on a line of its own, after a newline, so a test that leaves a partial line or
replaces `sys.stdout` cannot merge into it or swallow it (Fable, deep dive area 4, finding 9).
"""

import ast
import contextlib
import importlib
import os
import random
import sys
from pathlib import Path


def collect_tests(source: str) -> list[str]:
    """The module-level `def test_*` names in source order; `async def` is not collected."""
    tree = ast.parse(source)
    return [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    ]


def _kind(exc: BaseException) -> str:
    """A built-in exception's type name; any other class is "Exception", so no chosen text shows."""
    return type(exc).__name__ if type(exc).__module__ == "builtins" else "Exception"


STARTED = "t2-runner started"  # the first line, before anything of the suite runs


def _verdict(line: str) -> None:
    """`line` on a line of its own on descriptor 1, after whatever the tests left unflushed."""
    for stream in (sys.stdout, sys.__stdout__):
        with contextlib.suppress(Exception):
            stream.flush()  # type: ignore[union-attr]
    os.write(1, f"\n{line}\n".encode())


def main() -> int:
    print(STARTED, flush=True)
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))  # -P leaves the script's directory off sys.path
    try:
        names = collect_tests((here / "answer_tests.py").read_text(encoding="utf-8"))
        module = importlib.import_module("answer_tests")
    except BaseException as exc:  # noqa: BLE001 - an unloadable suite does not pass
        print(f"fail import: {_kind(exc)}")
        return 1
    passed = 0
    for name in names:
        random.seed(0)
        try:
            getattr(module, name)()
        except BaseException as exc:  # noqa: BLE001 - any raise, SystemExit included, fails the test
            print(f"fail {name}: {_kind(exc)}")
        else:
            passed += 1
    if names and passed == len(names):
        _verdict(f"ok {passed}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
