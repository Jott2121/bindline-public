"""Tests for tools/t2/testgen.py, IDs M-01..M-10.

They check the `testgen.mutant` design (docs/t2/generator-design.md, T2G-F2, F3 and F4; Fable
n-1 and n-3). Seeds are test-only: no test draws at T2's development seed or its scored seed
(T2 lines 37-39). The functions run here are the project's own synthetic templates.
"""

import ast
import builtins
import copy
import io
import json
import os
import subprocess
import sys
import tokenize
import types
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from tools.t2 import items, templates, testgen

REPO = Path(__file__).resolve().parents[2]
SEEDS = range(200)
FIELDS = sorted(
    (
        "family",
        "template",
        "name",
        "original",
        "mutant",
        "site",
        "operator",
        "witness",
        "reference_tests",
    )
)


def item(seed: int) -> dict[str, Any]:
    return cast("dict[str, Any]", json.loads(testgen.draw(np.random.default_rng(seed))))


def function(source: str, name: str) -> Callable[..., Any]:
    namespace: dict[str, Any] = {}
    exec(compile(source, "<subject>", "exec"), namespace)  # noqa: S102 - project templates
    return cast("Callable[..., Any]", namespace[name])


def tokens(source: str) -> list[str]:
    skip = {tokenize.NEWLINE, tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
    toks = tokenize.generate_tokens(io.StringIO(source).readline)
    return [t.string for t in toks if t.type not in skip]


@contextmanager
def subject(source: str) -> Iterator[None]:
    module = types.ModuleType("subject")
    exec(compile(source, "subject.py", "exec"), module.__dict__)  # noqa: S102 - project templates
    saved = sys.modules.get("subject")
    sys.modules["subject"] = module
    try:
        yield
    finally:
        if saved is None:
            del sys.modules["subject"]
        else:
            sys.modules["subject"] = saved


def reference_passes(tests: str, source: str) -> bool:
    """T2G-F8's rule in process: any raise, in the module body or the test, is "does not pass"."""
    try:
        with subject(source):
            namespace: dict[str, Any] = {}
            exec(compile(tests, "answer_tests.py", "exec"), namespace)  # noqa: S102 - generated here
            namespace["test_reference"]()
    except Exception:  # noqa: BLE001 - any raise is "does not pass" (T2G-F8)
        return False
    return True


def leaves_ok(value: object) -> bool:
    """Every container a list, every leaf an int that is not a bool, or a str (T2G-F4)."""
    if isinstance(value, list):
        return all(map(leaves_ok, value))
    return isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool))


class OnlyIntegers:
    """A generator offering `integers` only (T2G-F6: the draws use `rng.integers` alone)."""

    def __init__(self, seed: int) -> None:
        self._rng = np.random.default_rng(seed)

    def integers(self, *args: Any, **kwargs: Any) -> Any:
        return self._rng.integers(*args, **kwargs)


def test_m01_item_bytes_are_canonical_ascii_json_with_the_nine_fields() -> None:
    for seed in range(40):
        raw = testgen.draw(np.random.default_rng(seed))
        obj = json.loads(raw)
        assert raw == items.item_bytes(obj)
        assert not raw.endswith(b"\n")
        assert sorted(obj) == FIELDS
        assert obj["family"] == testgen.FAMILY == items.FAMILIES[1]
        assert obj["operator"] in testgen.OPERATORS
        assert all(leaves_ok(value) for value in obj.values())
        assert isinstance(obj["site"], int)
        assert isinstance(obj["witness"], list)


def test_m02_the_mutant_differs_from_the_original_at_one_token() -> None:
    for seed in SEEDS:
        obj = item(seed)
        tree = ast.parse(obj["original"])
        assert [type(node) for node in tree.body] == [ast.FunctionDef]
        assert cast("ast.FunctionDef", tree.body[0]).name == obj["name"]
        old, new = tokens(obj["original"]), tokens(obj["mutant"])
        if obj["operator"] == "NEG":
            longer, shorter = (new, old) if len(new) > len(old) else (old, new)
            assert len(longer) == len(shorter) + 1
            dropped = [i for i in range(len(longer)) if longer[:i] + longer[i + 1 :] == shorter]
            assert any(longer[i] == "not" for i in dropped)
        else:
            assert len(old) == len(new)
            assert sum(a != b for a, b in zip(old, new, strict=True)) == 1


def test_m03_the_witness_kills_the_mutant_and_the_reference_passes_only_on_the_original() -> None:
    for seed in SEEDS:
        obj = item(seed)
        original = function(obj["original"], obj["name"])
        mutant = function(obj["mutant"], obj["name"])
        expected = original(*copy.deepcopy(obj["witness"]))
        try:
            killed = mutant(*copy.deepcopy(obj["witness"])) != expected
        except Exception:  # noqa: BLE001 - a raising mutant is killed
            killed = True
        assert killed
        assert reference_passes(obj["reference_tests"], obj["original"])
        assert not reference_passes(obj["reference_tests"], obj["mutant"])


def test_m04_the_reference_keeps_the_answer_contract() -> None:
    for seed in range(40):
        obj = item(seed)
        tree = ast.parse(obj["reference_tests"])
        imports = [n for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom)]
        assert all(isinstance(n, ast.ImportFrom) for n in imports)
        froms = [n for n in imports if isinstance(n, ast.ImportFrom)]
        assert [(n.module, [a.name for a in n.names]) for n in froms] == [
            ("subject", [obj["name"]])
        ]
        tests = [n for n in tree.body if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
        assert [(type(t), t.name, t.args.args) for t in tests] == [
            (ast.FunctionDef, "test_reference", [])
        ]


def test_m05_the_draw_uses_rng_integers_only_and_repeats() -> None:
    for seed in range(20):
        expected = testgen.draw(np.random.default_rng(seed))
        assert testgen.draw(cast("np.random.Generator", OnlyIntegers(seed))) == expected
        assert testgen.draw(np.random.default_rng(seed)) == expected


def test_m06_the_bytes_do_not_depend_on_the_hash_seed() -> None:
    code = (
        "import numpy as np\nfrom tools.t2 import testgen\n"
        "print(','.join(testgen.draw(np.random.default_rng(s)).hex() for s in range(40)))"
    )
    outs = set()
    for hash_seed in ("1", "2"):
        env = {**os.environ, "PYTHONHASHSEED": hash_seed}
        run = subprocess.run(  # noqa: S603 - this interpreter, test-built arguments
            [sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True, check=True
        )
        outs.add(run.stdout)
    here = ",".join(testgen.draw(np.random.default_rng(s)).hex() for s in range(40))
    assert outs == {(here + "\n").encode()}


def test_m07_every_template_and_operator_is_reached() -> None:
    seen = Counter((obj["template"], obj["operator"]) for obj in map(item, SEEDS))
    assert {t for t, _ in seen} == {t.key for t in templates.TEMPLATES}
    assert {op for _, op in seen} == set(testgen.OPERATORS)


PLACEHOLDERS = ("__f", "__p0", "__p1")  # names no template contains
BANNED: tuple[type[ast.AST], ...] = (ast.While, ast.Import, ast.ImportFrom, ast.Set, ast.Dict)
BANNED += (ast.JoinedStr, ast.SetComp, ast.DictComp, ast.Global, ast.Nonlocal, ast.Lambda)
BANNED += (ast.Try, ast.TryStar, ast.Raise, ast.Yield, ast.YieldFrom, ast.Await, ast.AsyncFor)
BANNED += (ast.AsyncFunctionDef, ast.ClassDef, ast.With)
BUILTINS_ALLOWED = {"chr", "int", "len", "max", "min", "ord", "range", "str"}
INT_CAP = 10**6
DRAWN_NAMES = {w for words in testgen.PARAM_NAMES.values() for w in words}
DRAWN_NAMES |= set(testgen.FUNCTION_NAMES)

DEAD = templates.Template(
    key="dead_secret_key",
    args=(("int", 1, 5),),
    consts=(),
    variants=("def {f}({p0}):\n    return {p0} $(AOR:+) 0\n",),
    probes=lambda _consts: [(3,)],
)


def test_m08_no_killable_mutant_fails_loudly_naming_only_family_and_position() -> None:
    dead = testgen.make_draw((DEAD,))
    message = "testgen.mutant: no killable mutant after 32 discards"
    with pytest.raises(testgen.NoKillableMutantError) as raised:
        dead(np.random.default_rng(1))
    assert str(raised.value) == message
    calls = iter(range(10))

    def third_fails(rng: np.random.Generator) -> bytes:
        return b"x" if next(calls) < 2 else dead(rng)

    with pytest.raises(testgen.NoKillableMutantError) as again:
        items.draw_items(third_fails, 1, 3)
    assert str(again.value) == message + "; position 2"


def lint(template: templates.Template, variant: str) -> list[str]:
    """T2G-F3's template rules for one variant, as a list of the rules it breaks (Fable m-6)."""
    consts = {name: low for name, low, _ in template.consts}
    params = PLACEHOLDERS[1 : 1 + len(template.args)]
    source = testgen.render(variant, PLACEHOLDERS[0], params, consts)
    nodes = list(ast.walk(ast.parse(source)))
    names = [n for n in nodes if isinstance(n, ast.Name)]
    used = {n.id for n in names}
    stored = {n.id for n in names if isinstance(n.ctx, ast.Store)}
    loaded = {n.id for n in names if isinstance(n.ctx, ast.Load)}
    ops = [n.op for n in nodes if isinstance(n, ast.BinOp | ast.AugAssign)]
    arguments = [n for n in nodes if isinstance(n, ast.arguments)]
    defined = {n.name for n in nodes if isinstance(n, ast.FunctionDef)} - {PLACEHOLDERS[0]}
    constants = [n.value for n in nodes if isinstance(n, ast.Constant)]
    checks = {
        "8 to 25 lines": 8 <= source.count("\n") <= 25,
        "ends with a newline": variant.endswith("\n"),
        "a mutation site": bool(testgen.sites(variant)),
        "no banned node": not [n for n in nodes if isinstance(n, BANNED)],
        "no ** or /": not [o for o in ops if isinstance(o, ast.Pow | ast.Div)],
        "no drawable name": not used & DRAWN_NAMES,
        "no builtin rebound": not stored & set(dir(builtins)),
        "no set or dict": not used & {"set", "dict", "frozenset"},
        "no parameter rebound": not stored & set(params),
        "every parameter read": set(params) <= loaded,
        "no defaults": not [a for a in arguments if a.defaults or a.kw_defaults],
        "no recursion": PLACEHOLDERS[0] not in loaded,
        "allowed builtins only": loaded & set(dir(builtins)) <= BUILTINS_ALLOWED,
        "no function shadows a name": not defined & (set(dir(builtins)) | DRAWN_NAMES),
        "int, str or None constants": all(
            c is None or isinstance(c, str) or (type(c) is int and abs(c) <= INT_CAP)
            for c in constants
        ),
    }
    return [rule for rule, ok in checks.items() if not ok]


def test_m09_templates_follow_the_design_rules() -> None:
    assert len(templates.TEMPLATES) == 12  # "about twelve" (T2G-F3)
    assert len({t.key for t in templates.TEMPLATES}) == len(templates.TEMPLATES)
    for template in templates.TEMPLATES:
        assert 2 <= len(template.variants) <= 3
        assert all(low >= 1 for _, low, _ in template.consts)
        for variant in template.variants:
            assert lint(template, variant) == [], template.key


BODY = "    total = 0\n" * 6


@pytest.mark.parametrize(
    ("line", "rule"),
    [
        ("seen = {v for v in {p0}}", "no banned node"),
        ("seen = {v: 1 for v in {p0}}", "no banned node"),
        ("global total", "no banned node"),
        ("seen = set({p0})", "no set or dict"),
        ("half = total / 2", "no ** or /"),
        ("{p0} = 0", "no parameter rebound"),
        ("len = 0", "no builtin rebound"),
        ("values = 0", "no drawable name"),
        ("again = {f}({p0})", "no recursion"),
        ("g = {f}", "no recursion"),
        ("seen = hash({p0})", "allowed builtins only"),
        ("print({p0})", "allowed builtins only"),
        ("half = 0.5", "int, str or None constants"),
        ("big = 10000000", "int, str or None constants"),
        ("try:\n        pass\n    except Exception:\n        pass", "no banned node"),
        ("yield {p0}", "no banned node"),
        ("def len(x):\n        return x", "no function shadows a name"),
        ("def values():\n        return 0", "no function shadows a name"),
        ("try:\n        pass\n    except* Exception:\n        pass", "no banned node"),
        ("raise", "no banned node"),
        ("yield from {p0}", "no banned node"),
        ("await {p0}", "no banned node"),
        ("async for v in {p0}:\n        pass", "no banned node"),
        ("async def g():\n        pass", "no banned node"),
        ("class G:\n        pass", "no banned node"),
        ("with {p0}:\n        pass", "no banned node"),
        ("flag = True", "int, str or None constants"),
    ],
)
def test_m10_the_lint_rejects_each_broken_rule(line: str, rule: str) -> None:
    variant = f"def {{f}}({{p0}}):\n{BODY}    {line}\n    return $(AOR:+)1 if {{p0}} else 0\n"
    template = templates.Template("bad", (("int", 1, 5),), (), (variant,), lambda _c: [])
    assert rule in lint(template, variant)
    unused = "def {f}({p0}):\n" + BODY + "    return $(AOR:+)1\n"
    assert "every parameter read" in lint(
        templates.Template("u", (("int", 1, 5),), (), (unused,), lambda _c: []), unused
    )
    defaults = (
        "def {f}({p0}):\n"
        + BODY
        + "    def g(x=1):\n        return x\n    return $(AOR:+)g({p0})\n"
    )
    assert "no defaults" in lint(
        templates.Template("d", (("int", 1, 5),), (), (defaults,), lambda _c: []), defaults
    )

    short = "def {f}({p0}):\n    return $(AOR:+){p0}\n"
    assert "8 to 25 lines" in lint(
        templates.Template("s", (("int", 1, 5),), (), (short,), lambda _c: []), short
    )
    unended = "def {f}({p0}):\n" + BODY + "    total = 0\n" + "    return $(AOR:+){p0}"
    assert "ends with a newline" in lint(
        templates.Template("e", (("int", 1, 5),), (), (unended,), lambda _c: []), unended
    )
    siteless = "def {f}({p0}):\n" + BODY + "    return {p0}\n"
    assert "a mutation site" in lint(
        templates.Template("n", (("int", 1, 5),), (), (siteless,), lambda _c: []), siteless
    )
