"""Tests for tools/t2/render.py and tools/t2/prompt/system.txt, IDs P-01..P-05 (T2G-F7, R3).

Seeds are test-only: no test draws at T2's development seed or its scored seed (T2 lines 37-39).
"""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tools.t2 import recon, render, testgen

SYSTEM = Path(render.__file__).parent / "prompt" / "system.txt"
# The adjudicator's source-reading ban (T2G-F8), as system.txt must state it (Fable B-1 on #59).
BANNED_MODULES = "inspect, dis, linecache, tokenize, ast, importlib, pathlib, io, codecs, mmap, "
BANNED_MODULES += "marshal, runpy, zipimport, pkgutil, site, builtins, pydoc or traceback"
BANNED_CALLS = "open, compile, exec, eval, __import__, globals, vars or locals"
BANNED_NAMES = "__file__, __builtins__, __loader__, __spec__ or __cached__"
BANNED_ATTRS = "__code__, __file__, __spec__, __loader__, __cached__ or __globals__"


def items(draw: Any, n: int = 30) -> list[tuple[bytes, dict[str, Any]]]:
    out = []
    for seed in range(n):
        raw = draw(np.random.default_rng(seed))
        out.append((raw, json.loads(raw)))
    return out


def test_p01_the_system_prompt_has_no_slots_and_states_both_formats() -> None:
    text = SYSTEM.read_text(encoding="utf-8")
    assert render.system() == text
    assert text.isascii()
    assert "{" not in text
    assert "}" not in text
    for needle in (
        "FAULT: <kind> <id>",
        "```python",
        "from subject import <name>",
        "test_",
        "source code",
        f"- an import of {BANNED_MODULES};\n",
        f"- a call of {BANNED_CALLS};\n",
        f"- the names {BANNED_NAMES};\n",
        f"- the attributes or strings {BANNED_ATTRS}.\n",
        "once as given, and once as a changed copy",
    ):
        assert needle in text
    for kind in recon.KINDS:
        assert f"- {kind}:" in text
    for operator in testgen.OPERATORS:
        assert f"- {operator}:" in text


def test_p02_a_recon_message_shows_both_sets_and_never_the_answer() -> None:
    for raw, obj in items(recon.draw):
        text = render.user(raw)
        assert text.isascii()
        assert "\n".join(obj["set_a"]) in text
        assert "\n".join(obj["set_b"]) in text
        assert text.index("\n".join(obj["set_a"])) < text.index("\n".join(obj["set_b"]))
        assert obj["reference"] not in text
        assert "FAULT" not in text
        assert text.count("```") == 4
        assert text.count("\n```csv\n") == 2
        assert text.endswith("\n```\n")


def test_p03_a_testgen_message_shows_the_original_only() -> None:
    for raw, obj in items(testgen.draw):
        text = render.user(raw)
        assert text.isascii()
        assert obj["original"] in text
        assert f"Function name: {obj['name']}\n" in text
        assert obj["mutant"] not in text
        assert obj["reference_tests"] not in text
        assert obj["operator"] not in text
        assert text.count("```") == 2
        assert obj["original"].endswith("\n")
        assert text.endswith(f"\n```python\n{obj['original']}```\n")


def test_p04_rendering_is_pinned_for_a_fixed_item() -> None:
    recon_item = b'{"family":"recon.faulted","set_a":["R0001,2026-01-02,cash,10.00"],'
    recon_item += b'"set_b":["R0001,2026-01-02,cash,10.50"],"reference":"amount R0001"}'
    assert render.user(recon_item) == (
        "Task kind 1: name the planted fault.\n\n"
        "Set A:\n```csv\nid,date,account,amount\nR0001,2026-01-02,cash,10.00\n```\n\n"
        "Set B:\n```csv\nid,date,account,amount\nR0001,2026-01-02,cash,10.50\n```\n"
    )
    testgen_item = b'{"family":"testgen.mutant","name":"f",'
    testgen_item += b'"original":"def f(x):\\n    return x\\n",'
    testgen_item += b'"mutant":"def f(x):\\n    return -x\\n"}'
    assert render.user(testgen_item) == (
        "Task kind 2: write tests that catch a planted change.\n\n"
        "Function name: f\n\n```python\ndef f(x):\n    return x\n```\n"
    )


def test_p05_an_unknown_family_is_refused() -> None:
    with pytest.raises(ValueError, match="family"):
        render.user(b'{"family":"other"}')
