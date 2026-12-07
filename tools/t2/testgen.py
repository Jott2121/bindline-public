"""T2 `testgen.mutant` items (T2 line 7; docs/t2/generator-design.md, T2G-F2, F3 and F4).

An item is a synthetic Python function (the original), a copy with one planted change at one
marked site (the mutant, never shown to a model), and a reference test module that passes on the
original and fails on the mutant. The functions come from the project's own TEMPLATES.

A template variant is function source with these slots:
- `{f}` is the function name, and `{p0}`, `{p1}` are the parameter names;
- `$(CRP:c0)` is the integer constant c0, at a mutation site;
- `$(ROR:<)`, `$(AOR:+)`, `$(LCR:and)` and `$(NEG:)` are the other mutation sites, each holding
  its original token (for NEG, "" or "not ").

Everything is drawn from the one generator with `rng.integers` only, in this order:
1. the template, uniform over TEMPLATES, then its variant;
2. the function name, each parameter name (a name already taken is drawn again), then each
   constant in order;
3. per attempt: the site, uniform over the variant's sites; the operator's variant; then
   N_DRAWN inputs, argument by argument.

The original and the mutant run on the template's boundary probes, then on the attempt's drawn
inputs. The first input on which the original returns and the mutant returns a different value,
or raises, is the witness. With none the mutant is equivalent: the attempt is discarded and the
next one drawn. After MAX_DISCARDS discards the draw fails with NoKillableMutantError, which names
no template and no item content (Fable n-1). Templates use no sets, dicts or string hashing, so
no output depends on the hash seed (Fable n-3), and their loops are `for` loops over finite
iterables, so no mutant runs forever.
"""

import copy
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np

from tools.t2.items import Draw, DrawError, item_bytes
from tools.t2.templates import TEMPLATES, Arg, Template

FAMILY = "testgen.mutant"
OPERATORS = ("ROR", "AOR", "CRP", "LCR", "NEG")
MAX_DISCARDS = 32
N_DRAWN = 50
SITE = re.compile(r"\$\((ROR|AOR|CRP|LCR|NEG):([^)]*)\)")
FLIP = {"<": "<=", "<=": "<", ">": ">=", ">=": ">", "==": "!=", "!=": "==", "+": "-", "-": "+"}
FLIP |= {"and": "or", "or": "and", "": "not ", "not ": ""}
FUNCTION_NAMES = ("tally", "measure", "reckon", "settle", "gauge", "sift", "weigh", "survey")
PARAM_NAMES = {
    "ints": ("values", "items", "data", "entries", "batch", "series"),
    "int": ("k", "n", "limit", "target", "step", "bound"),
    "str": ("text", "word", "label", "line", "token", "chars"),
}


class NoKillableMutantError(DrawError):
    """No killable mutant within MAX_DISCARDS attempts: a generator bug, fixed on dev items."""


def sites(variant: str) -> list[tuple[str, str]]:
    """The variant's mutation sites in text order, as (operator, original token)."""
    return [(m[1], m[2]) for m in SITE.finditer(variant)]


def render(
    variant: str,
    name: str,
    params: Sequence[str],
    consts: Mapping[str, int],
    mutation: tuple[int, str] | None = None,
) -> str:
    """The variant's source; `mutation` = (site number, token) puts the token at that site."""
    site, token = mutation if mutation is not None else (-1, "")
    out = variant.replace("{f}", name)
    for i, param in enumerate(params):
        out = out.replace(f"{{p{i}}}", param)
    numbered = iter(range(len(sites(variant))))

    def fill(m: re.Match[str]) -> str:
        if next(numbered) == site:
            return token
        return str(consts[m[2]]) if m[1] == "CRP" else m[2]

    return SITE.sub(fill, out)


def _int(rng: np.random.Generator, low: int, high: int) -> int:
    """One draw from low to high, both included."""
    return int(rng.integers(low, high + 1))


def _arg(rng: np.random.Generator, arg: Arg) -> Any:
    if arg[0] == "int":
        return _int(rng, arg[1], arg[2])
    if arg[0] == "ints":
        return [_int(rng, arg[1], arg[2]) for _ in range(_int(rng, 0, arg[3]))]
    return "".join(arg[1][_int(rng, 0, len(arg[1]) - 1)] for _ in range(_int(rng, 0, arg[2])))


def _function(source: str, name: str) -> Callable[..., Any]:
    namespace: dict[str, Any] = {}
    exec(compile(source, "<template>", "exec"), namespace)  # noqa: S102 - the project's templates
    function: Callable[..., Any] = namespace[name]
    return function


def _run(function: Callable[..., Any], args: tuple[Any, ...]) -> tuple[bool, Any]:
    """(True, value) if the call returns, (False, None) if it raises; args are copied first."""
    try:
        return True, function(*copy.deepcopy(args))
    except Exception:  # noqa: BLE001 - a raise is an outcome, not an error of the draw
        return False, None


def _reference(name: str, witness: tuple[Any, ...], expected: Any) -> str:
    """The one-test module of T2G-F2, keeping the answer contract of T2G-F7."""
    args = ", ".join(repr(a) for a in witness)
    return (
        f"from subject import {name}\n\n\n"
        f"def test_reference():\n    assert {name}({args}) == {expected!r}\n"
    )


def make_draw(templates: Sequence[Template]) -> Draw:
    """A `testgen.mutant` draw over `templates` (the module's `draw` uses TEMPLATES)."""

    def draw(rng: np.random.Generator) -> bytes:
        template = templates[_int(rng, 0, len(templates) - 1)]
        variant = template.variants[_int(rng, 0, len(template.variants) - 1)]
        name = FUNCTION_NAMES[_int(rng, 0, len(FUNCTION_NAMES) - 1)]
        params: list[str] = []
        for arg in template.args:
            words = PARAM_NAMES[arg[0]]
            word = words[_int(rng, 0, len(words) - 1)]
            while word in params:
                word = words[_int(rng, 0, len(words) - 1)]
            params.append(word)
        consts = {c: _int(rng, low, high) for c, low, high in template.consts}
        original_source = render(variant, name, params, consts)
        original = _function(original_source, name)
        marks = sites(variant)
        for _ in range(MAX_DISCARDS):
            site = _int(rng, 0, len(marks) - 1)
            operator, token = marks[site]
            if operator == "CRP":
                options = [str(consts[token] + 1), str(consts[token] - 1)]
            else:
                options = [FLIP[token]]
            new = options[_int(rng, 0, len(options) - 1)]
            drawn = [tuple(_arg(rng, arg) for arg in template.args) for _ in range(N_DRAWN)]
            mutant_source = render(variant, name, params, consts, (site, new))
            mutant = _function(mutant_source, name)
            for args in [*template.probes(consts), *drawn]:
                returned, expected = _run(original, args)
                if not returned:
                    continue
                if _run(mutant, args) != (True, expected):
                    return item_bytes(
                        {
                            "family": FAMILY,
                            "template": template.key,
                            "name": name,
                            "original": original_source,
                            "mutant": mutant_source,
                            "site": site,
                            "operator": operator,
                            "witness": list(args),
                            "reference_tests": _reference(name, args, expected),
                        }
                    )
        raise NoKillableMutantError(f"{FAMILY}: no killable mutant after {MAX_DISCARDS} discards")

    return draw


draw = make_draw(TEMPLATES)
