"""The `testgen.mutant` function templates (docs/t2/generator-design.md, T2G-F3).

Each template is one pure function of ints, strings or lists, 8 to 25 lines long, with no imports,
I/O or randomness, no sets, dicts or f-strings, and only `for` loops over finite iterables. It is
written for this project under the repository's licence; no third-party or benchmark code is used.
`tools/t2/testgen.py` describes the slots: `{f}`, `{p0}`, `{p1}` and the `$(OP:token)` sites. A
template's probes are the boundary inputs built from its drawn constants (T2G-F3).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

Arg = tuple[
    Any, ...
]  # ("int", low, high) | ("ints", low, high, max_len) | ("str", alphabet, max_len)


@dataclass(frozen=True)
class Template:
    key: str
    args: tuple[Arg, ...]
    consts: tuple[tuple[str, int, int], ...]  # (name, low, high), both included
    variants: tuple[str, ...]
    probes: Callable[[Mapping[str, int]], list[tuple[Any, ...]]]


def _ramp(consts: Mapping[str, int], *steps: int) -> list[tuple[Any, ...]]:
    c = consts["c0"]
    return [(list(range(-c - 2, c + 3)), step) for step in steps]


TEMPLATES = (
    Template(
        key="window_sum",
        args=(("ints", -2, 12, 8),),
        consts=(("c0", 1, 4), ("c1", 5, 9)),
        variants=(
            """def {f}({p0}):
    total = 0
    count = 0
    for x in {p0}:
        if x $(ROR:>=) $(CRP:c0) $(LCR:and) x $(ROR:<=) $(CRP:c1):
            total = total $(AOR:+) x
            count = count $(AOR:+) 1
    if count $(ROR:==) 0:
        return [-1, 0]
    return [total, count]
""",
            """def {f}({p0}):
    kept = []
    for x in {p0}:
        if $(NEG:)x $(ROR:<) $(CRP:c0):
            continue
        if x $(ROR:>) $(CRP:c1):
            break
        kept.append(x)
    total = 0
    for x in kept:
        total = total $(AOR:+) x
    return [total, len(kept)]
""",
        ),
        probes=lambda c: (
            [([v],) for v in (c["c0"] - 1, c["c0"], c["c0"] + 1, c["c1"] - 1, c["c1"], c["c1"] + 1)]
            + [([],), ([c["c0"], c["c1"]],)]
        ),
    ),
    Template(
        key="runs",
        args=(("str", "ab", 10),),
        consts=(("c0", 2, 3),),
        variants=(
            """def {f}({p0}):
    best = 0
    run = 0
    prev = ""
    for ch in {p0}:
        if ch $(ROR:==) prev:
            run = run $(AOR:+) 1
        else:
            run = 1
        if run > best:
            best = run
        prev = ch
    if best $(ROR:<) $(CRP:c0):
        return 0
    return best
""",
            """def {f}({p0}):
    pieces = []
    run = 0
    prev = ""
    for ch in {p0}:
        if ch $(ROR:!=) prev $(LCR:and) run $(ROR:>) 0:
            pieces.append(prev + str(run))
            run = 0
        run = run $(AOR:+) 1
        prev = ch
    if run $(ROR:>) 0:
        pieces.append(prev + str(run))
    return "".join(pieces)
""",
        ),
        probes=lambda c: (
            [("a" * n,) for n in (0, c["c0"] - 1, c["c0"], c["c0"] + 1)] + [("ab",), ("abba",)]
        ),
    ),
    Template(
        key="clamp",
        args=(("ints", -10, 10, 6), ("int", -3, 3)),
        consts=(("c0", 5, 15),),
        variants=(
            """def {f}({p0}, {p1}):
    out = []
    clipped = 0
    for x in {p0}:
        y = x * {p1} $(AOR:-) 1
        if y $(ROR:>) $(CRP:c0):
            y = $(CRP:c0)
            clipped = clipped $(AOR:+) 1
        if y $(ROR:<) -$(CRP:c0):
            y = -$(CRP:c0)
            clipped = clipped $(AOR:+) 1
        out.append(y)
    return [out, clipped]
""",
            """def {f}({p0}, {p1}):
    out = []
    for x in {p0}:
        y = x $(AOR:+) {p1}
        if y $(ROR:>=) $(CRP:c0) $(LCR:or) y $(ROR:<=) -$(CRP:c0):
            out.append(0)
        else:
            out.append(y)
    return out
""",
        ),
        probes=lambda c: _ramp(c, 1, 0, -1, 2),
    ),
    Template(
        key="positions",
        args=(("ints", 0, 4, 8), ("int", 0, 4)),
        consts=(("c0", 1, 3),),
        variants=(
            """def {f}({p0}, {p1}):
    pos = -1
    i = 0
    for x in {p0}:
        if x $(ROR:==) {p1} $(LCR:and) pos $(ROR:<) 0:
            pos = i
        i = i $(AOR:+) 1
    if pos $(ROR:>=) $(CRP:c0):
        return pos
    return -1
""",
            """def {f}({p0}, {p1}):
    found = []
    i = 0
    for x in {p0}:
        if $(NEG:)x $(ROR:==) {p1}:
            found.append(i)
        i = i $(AOR:+) 1
    if len(found) $(ROR:>) $(CRP:c0):
        return found[$(CRP:c0)]
    return -1
""",
        ),
        probes=lambda _c: (
            [([2] * n, 2) for n in range(6)]
            + [([0] * n + [2], 2) for n in range(5)]
            + [([0, 2, 1, 2, 0, 2], 2), ([9, 2, 9, 2], 2), ([2, 9, 9, 9, 2], 2)]
            + [([1, 0, 2], 2), ([0, 0, 0], 0)]
        ),
    ),
    Template(
        key="running_max",
        args=(("ints", -5, 15, 8),),
        consts=(("c0", 2, 3),),
        variants=(
            """def {f}({p0}):
    best = None
    records = 0
    gaps = 0
    for x in {p0}:
        if best is None $(LCR:or) x $(ROR:>) best:
            if best is not None $(LCR:and) x $(AOR:-) best $(ROR:>=) $(CRP:c0):
                gaps = gaps $(AOR:+) 1
            best = x
            records = records $(AOR:+) 1
    return [records, gaps]
""",
            """def {f}({p0}):
    out = []
    low = 0
    for x in {p0}:
        if $(NEG:)x < low:
            low = x
        out.append(x $(AOR:-) low)
    total = 0
    for v in out:
        if v $(ROR:>) $(CRP:c0):
            total = total $(AOR:+) v
    return total
""",
        ),
        probes=lambda c: [
            ([],),
            ([0, c["c0"]],),
            ([0, c["c0"] - 1],),
            ([0, c["c0"] + 1],),
            ([3, 1, 5],),
            ([5, 5],),
            ([-1, c["c0"]],),
            ([-2, c["c0"] - 1, c["c0"] + 1],),
        ],
    ),
    Template(
        key="buckets",
        args=(("ints", 0, 20, 8),),
        consts=(("c0", 2, 5), ("c1", 3, 5)),
        variants=(
            """def {f}({p0}):
    counts = [0] * $(CRP:c1)
    overflow = 0
    for x in {p0}:
        b = x // $(CRP:c0)
        if b $(ROR:<) $(CRP:c1):
            counts[b] = counts[b] $(AOR:+) 1
        else:
            overflow = overflow $(AOR:+) 1
    counts.append(overflow)
    return counts
""",
            """def {f}({p0}):
    counts = []
    for i in range($(CRP:c1)):
        hits = 0
        for x in {p0}:
            if x $(ROR:>=) i * $(CRP:c0) $(LCR:and) x $(ROR:<) (i + 1) * $(CRP:c0):
                hits = hits $(AOR:+) 1
        counts.append(hits)
    return counts
""",
        ),
        probes=lambda c: [
            ([k * c["c0"] for k in range(c["c1"] + 1)],),
            ([k * c["c0"] - 1 for k in range(1, c["c1"] + 2)],),
            ([c["c0"] * c["c1"]],),
            ([c["c0"] * c["c1"] - 1],),
            ([c["c0"] - 1],),
            ([c["c0"]],),
            ([],),
        ],
    ),
    Template(
        key="shift",
        args=(("str", "abcdmnwxyz", 8), ("int", -3, 3)),
        consts=(("c0", 1, 3),),
        variants=(
            """def {f}({p0}, {p1}):
    out = ""
    moved = 0
    for ch in {p0}:
        idx = ord(ch) - 97
        idx = (idx $(AOR:+) {p1}) % 26
        if idx $(ROR:!=) ord(ch) - 97:
            moved = moved $(AOR:+) 1
        out = out + chr(idx + 97)
    if moved $(ROR:>) $(CRP:c0):
        return out
    return out.upper()
""",
            """def {f}({p0}, {p1}):
    out = []
    for ch in {p0}:
        idx = ord(ch) - 97
        if idx $(ROR:<) $(CRP:c0) $(LCR:or) idx $(ROR:>=) 26 - $(CRP:c0):
            out.append("_")
        else:
            out.append(chr(idx $(AOR:+) {p1} + 97))
    return "".join(out)
""",
        ),
        probes=lambda c: [
            ("abcdmnwxyz", 1),
            ("abcdmnwxyz", 0),
            ("abcdmnwxyz", -1),
            ("", 0),
            ("a" * c["c0"], 1),
            ("a" * (c["c0"] + 1), 1),
            ("ab", 0),
        ],
    ),
    Template(
        key="letter_score",
        args=(("str", "aeibcd", 10),),
        consts=(("c0", 2, 4),),
        variants=(
            """def {f}({p0}):
    score = 0
    streak = 0
    for ch in {p0}:
        if ch in "aei":
            score = score $(AOR:+) $(CRP:c0)
            streak = 0
        else:
            streak = streak $(AOR:+) 1
            if streak $(ROR:>) 1:
                score = score $(AOR:-) 1
    return score
""",
            """def {f}({p0}):
    vowels = 0
    others = 0
    for ch in {p0}:
        if $(NEG:)(ch in "aei"):
            vowels = vowels $(AOR:+) 1
        else:
            others = others $(AOR:+) 1
    if vowels * $(CRP:c0) $(ROR:>=) others:
        return vowels
    return -others
""",
        ),
        probes=lambda c: [
            ("",),
            ("a",),
            ("b",),
            ("bb",),
            ("bab",),
            ("a" + "b" * c["c0"],),
            ("a" + "b" * (c["c0"] + 1),),
            ("a" + "b" * (c["c0"] - 1),),
        ],
    ),
    Template(
        key="pairs",
        args=(("ints", -3, 6, 6), ("int", 0, 6)),
        consts=(("c0", 2, 4),),
        variants=(
            """def {f}({p0}, {p1}):
    count = 0
    size = len({p0})
    for i in range(size):
        for j in range(i $(AOR:+) 1, size):
            if {p0}[i] $(AOR:+) {p0}[j] $(ROR:==) {p1}:
                count = count $(AOR:+) 1
    if count $(ROR:>) $(CRP:c0):
        return -1
    return count
""",
            """def {f}({p0}, {p1}):
    best = -1
    for i in range(len({p0})):
        for j in range(len({p0})):
            if i $(ROR:<) j $(LCR:and) {p0}[i] $(AOR:+) {p0}[j] $(ROR:<=) {p1}:
                s = {p0}[i] + {p0}[j]
                if s > best:
                    best = s
    if best $(ROR:<) $(CRP:c0):
        return -1
    return best
""",
        ),
        probes=lambda c: [
            ([1, 2, 3, 0], 3),
            ([2] * 6, 4),
            *[([0] + [2] * k, 2) for k in range(c["c0"] - 1, c["c0"] + 3)],
            ([1, 2], 3),
            ([3], 6),
            ([], 0),
            ([c["c0"], 0], c["c0"]),
            ([c["c0"] - 1, 0], c["c0"]),
            ([c["c0"], 0, 1], c["c0"]),
        ],
    ),
    Template(
        key="interleave",
        args=(("ints", 0, 9, 6), ("ints", 0, 9, 6)),
        consts=(("c0", 1, 3),),
        variants=(
            """def {f}({p0}, {p1}):
    out = []
    size = max(len({p0}), len({p1}))
    for i in range(size):
        if i $(ROR:<) len({p0}):
            out.append({p0}[i])
        if i $(ROR:<) len({p1}) $(LCR:and) i $(ROR:>=) $(CRP:c0):
            out.append({p1}[i])
    return out
""",
            """def {f}({p0}, {p1}):
    total = 0
    for i in range(min(len({p0}), len({p1}))):
        d = {p0}[i] $(AOR:-) {p1}[i]
        if d < 0:
            d = -d
        if d $(ROR:>) $(CRP:c0):
            total = total $(AOR:+) d
    return total
""",
        ),
        probes=lambda c: [
            ([1, 2, 3, 4, 5], [6, 7, 8, 9, 5]),
            ([1], [4, 5, 6, 7]),
            ([1, 2, 3, 4], [4]),
            ([], []),
            ([c["c0"] + 1], [0]),
            ([c["c0"]], [0]),
            ([0], [c["c0"]]),
            ([0] * (c["c0"] + 1), [0] * c["c0"]),
        ],
    ),
    Template(
        key="digits",
        args=(("int", 0, 999),),
        consts=(("c0", 2, 12),),
        variants=(
            """def {f}({p0}):
    total = 0
    odd = 0
    for ch in str({p0}):
        d = int(ch)
        total = total $(AOR:+) d
        if d % 2 $(ROR:==) 1:
            odd = odd $(AOR:+) 1
    if total $(ROR:>=) $(CRP:c0):
        return [total, odd]
    return [0, odd]
""",
            """def {f}({p0}):
    digits = []
    for ch in str({p0}):
        digits.append(int(ch))
    total = 0
    for i in range(len(digits)):
        if i % 2 $(ROR:==) 0:
            total = total $(AOR:+) digits[i]
        else:
            total = total $(AOR:-) digits[i]
    return total * $(CRP:c0)
""",
        ),
        probes=lambda c: (
            [(int("1" * k),) for k in (c["c0"] - 1, c["c0"], c["c0"] + 1)]
            + [(0,), (7,), (12,), (19,), (909,)]
        ),
    ),
    Template(
        key="depth",
        args=(("str", "()x", 10),),
        consts=(("c0", 1, 2),),
        variants=(
            """def {f}({p0}):
    depth = 0
    best = 0
    for ch in {p0}:
        if ch $(ROR:==) "(":
            depth = depth $(AOR:+) 1
        if ch $(ROR:==) ")":
            depth = depth $(AOR:-) 1
        if depth $(ROR:<) 0:
            return -1
        if depth > best:
            best = depth
    return best if depth $(ROR:==) 0 else -$(CRP:c0)
""",
            """def {f}({p0}):
    opened = 0
    pairs = 0
    for ch in {p0}:
        if ch == "(":
            opened = opened $(AOR:+) 1
        elif ch == ")" $(LCR:and) opened $(ROR:>) 0:
            opened = opened $(AOR:-) 1
            pairs = pairs $(AOR:+) 1
    if opened $(ROR:>) $(CRP:c0):
        return -pairs
    return pairs
""",
        ),
        probes=lambda c: [
            ("",),
            ("()",),
            ("(())",),
            (")(",),
            ("(",),
            ("((",),
            ("(" * c["c0"] + ")",),
            ("(" * (c["c0"] + 1) + ")",),
            ("(" * (c["c0"] + 2) + ")",),
            ("())",),
            ("x(x)x",),
        ],
    ),
)
