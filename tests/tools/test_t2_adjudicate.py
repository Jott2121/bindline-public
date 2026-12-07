"""Tests for T2's answer formats, static contract, outcomes and test runner, IDs A-01..A-07.

They check docs/t2/generator-design.md, T2G-F7 and T2G-F8, with Fable's n-4 and n-6. Answers here
are hand-written; no T2 item is drawn.
"""

import os
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import pytest
from tools.t2 import adjudicate as adj
from tools.t2 import runner

RUNNER = Path(runner.__file__)
FMT, EMPTY = adj.Unparseable("format"), adj.Unparseable("empty")


@pytest.mark.parametrize(
    ("answer", "parsed"),
    [
        ("FAULT: amount R4821", "amount R4821"),
        ("I checked both sets.\n  FAULT:   Duplicate   R1002  \nDone.", "duplicate R1002"),
        ("", EMPTY),
        ("  \n\t", EMPTY),
        ("The fault is amount R4821.", FMT),
        ("FAULT: amount R4821\nFAULT: date R1002", FMT),
        ("FAULT: swapped R4821", FMT),
        ("FAULT: amount R48210", FMT),
        ("FAULT: amount 4821", FMT),
        ("Answer: FAULT: amount R4821", FMT),
        ("FAULT: amount R\u0661\u0662\u0663\u0664", FMT),
        ("FAULT:\u00a0amount\u00a0R4821", FMT),
    ],
)
def test_a01_recon_answers_need_exactly_one_fault_line(answer: str, parsed: object) -> None:
    assert adj.parse_recon(answer) == parsed


GOOD = "from subject import tally\n\n\ndef test_one():\n    assert tally([]) == 0\n"


@pytest.mark.parametrize(
    ("answer", "parsed"),
    [
        (f"Here you go.\n```python\n{GOOD}```\nThanks.", GOOD),
        (f"```python\n{GOOD}```\n```text\nnotes\n```", GOOD),
        ("", EMPTY),
        (" \n", EMPTY),
        (GOOD, FMT),
        (f"```python\n{GOOD}```\n```python\n{GOOD}```", FMT),
        (f"```python\n{GOOD}", FMT),
        (f"```py\n{GOOD}```", FMT),
        ("```python\ndef test_x(:\n    pass\n```", FMT),
        pytest.param("```python\nx = '\ud800'\n```", FMT, id="lone-surrogate"),
        pytest.param("```python\nx = " + "-" * 100_000 + "1\n```", FMT, id="deep-unary"),
        (f"  ```python\n{GOOD}  ```", FMT),
        (f"```python\n{GOOD}  ```", FMT),
    ],
)
def test_a02_testgen_answers_need_exactly_one_python_block_that_parses(
    answer: str, parsed: object
) -> None:
    assert adj.parse_testgen(answer) == parsed


def block(body: str) -> str:
    return f"```python\n{body}```"


@pytest.mark.parametrize(
    ("body", "keeps"),
    [
        (GOOD, True),
        ("from __future__ import annotations\nimport os.path\nimport random\n" + GOOD, True),
        ("import pytest\n" + GOOD, False),
        ("from . import subject\n" + GOOD, False),
        ("def helper():\n    import numpy\n" + GOOD, False),
        ("from subject import tally\n\n\ndef test_one(x):\n    pass\n", False),
        ("from subject import tally\n\n\ndef test_one(*args):\n    pass\n", False),
        ("from subject import tally\n\n\nasync def test_one():\n    pass\n", False),
        (GOOD + "\n\nasync def test_two():\n    pass\n", False),
        ("from subject import tally\n\n\ndef check_one():\n    pass\n", False),
        ("class TestAll:\n    def test_one(self):\n        pass\n", False),
        ("import inspect\n" + GOOD, False),
        ("from dis import dis\n" + GOOD, False),
        ("import linecache\n" + GOOD, False),
        ("import pathlib\n" + GOOD, False),
        (GOOD + "\n\ndef test_src():\n    assert 'x' in open('subject.py').read()\n", False),
        (GOOD + "\n\ndef test_code():\n    assert tally.__code__.co_consts\n", False),
        (GOOD + "\n\ndef test_file():\n    assert __import__('subject').__file__\n", False),
        (GOOD + "\n\ndef test_eval():\n    assert eval('1') == 1\n", False),
        (GOOD + "\n\ndef test_attr():\n    assert getattr(tally, '__code__')\n", False),
        ("import builtins\n" + GOOD, False),
        (GOOD + "\n\ndef test_b():\n    assert __builtins__\n", False),
        ("import traceback\n" + GOOD, False),
        (GOOD + "\n\ndef test_l():\n    assert __loader__.get_data('subject.py')\n", False),
        (GOOD + "\n\ndef test_s():\n    assert __spec__\n", False),
        ("def helper(vars):\n    return vars\n\n\n" + GOOD, True),
        (GOOD + "\n\ndef test_local():\n    globals = 1\n    assert globals\n", True),
    ],
)
def test_a03_the_static_contract_check(body: str, *, keeps: bool) -> None:
    assert adj.parse_testgen(block(body)) == (body if keeps else FMT)


def test_a04_wrong_unparseable_and_timeout_are_errors() -> None:
    assert [adj.error(o) for o in ("correct", "wrong", "unparseable", "timeout")] == [0, 1, 1, 1]


def run_suite(
    tmp_path: Path, tests: str, subject: str = "def tally(xs):\n    return 0\n"
) -> list[str]:
    (tmp_path / "subject.py").write_text(subject, encoding="utf-8")
    (tmp_path / "answer_tests.py").write_text(tests, encoding="utf-8")
    shutil.copy(RUNNER, tmp_path / "runner.py")
    done = subprocess.run(
        [sys.executable, "-P", "-s", "-S", "runner.py"],
        cwd=tmp_path,
        env={"PYTHONHASHSEED": "0", "PATH": os.environ.get("PATH", "")},
        capture_output=True,
        text=True,
        check=False,
    )
    lines = done.stdout.splitlines()
    return [str(done.returncode), lines[-1] if lines else ""]


@pytest.mark.parametrize(
    ("tests", "expected"),
    [
        (GOOD + "\n\ndef test_two():\n    assert tally([1]) == 0\n", ["0", "ok 2"]),
        (
            GOOD + "\n\ndef test_two():\n    assert tally([1]) == 1\n",
            ["1", "fail test_two: AssertionError"],
        ),
        ("from subject import tally\n", ["1", "t2-runner started"]),
        (
            "from subject import tally\n\n\nasync def test_one():\n    pass\n",
            ["1", "t2-runner started"],
        ),
        ("import pytest\n" + GOOD, ["1", "fail import: ModuleNotFoundError"]),
        ("import sys\n\n\ndef test_one():\n    sys.exit(0)\n", ["1", "fail test_one: SystemExit"]),
        (
            "from subject import tally\nassert tally([1]) == 7, repr(tally)\n",
            ["1", "fail import: AssertionError"],
        ),
        (
            "def test_one():\n    raise type('leak_secret', (Exception,), {})()\n",
            ["1", "fail test_one: Exception"],
        ),
    ],
)
def test_a05_the_runner_passes_only_when_every_collected_test_returns(
    tmp_path: Path, tests: str, expected: list[str]
) -> None:
    assert run_suite(tmp_path, tests) == expected


def test_a06_random_is_seeded_before_each_test(tmp_path: Path) -> None:
    tests = (
        "import random\n\nFIRST = []\n\n\ndef test_a():\n    FIRST.append(random.random())\n\n\n"
        "def test_b():\n    assert random.random() == FIRST[0]\n"
    )
    assert run_suite(tmp_path, tests) == ["0", "ok 2"]


def test_a07_the_static_check_and_the_runner_collect_tests_by_one_rule() -> None:
    assert vars(adj)["collect_tests"] is runner.collect_tests
    source = (
        "def test_b():\n    pass\n\n\nasync def test_c():\n    pass\n\n\ndef test_a():\n    pass\n"
    )
    assert runner.collect_tests(source) == ["test_b", "test_a"]


def test_a08_parsing_does_not_depend_on_the_warning_filters() -> None:
    body = "import re\n\n\ndef test_one():\n    assert re.match('\\d', '1')\n"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert adj.parse_testgen(block(body)) == body
