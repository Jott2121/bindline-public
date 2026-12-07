"""T2 item sets: the seeded draw stream and the dev-duplicate rule (T2 lines 5-7, 30, 37-39).

T2 names two task families (lines 5-7) and defines each in one sentence; what an item contains is
set by docs/t2/generator-design.md. Each family generator is a `Draw` in its own module
(`recon.py`, `testgen.py`): it takes the one numpy generator and returns one item's generator
output bytes (`item_bytes`), the bytes that line 38 compares and line 37 hashes.

What is built: the draw stream, one `numpy.random.default_rng(seed)` per item set, drawn in order
(COMMON §2; T2 lines 37-38); the development set, 10 items at seed `20261026` (line 38); and line
38's rule that a scored item identical to a development item is replaced by the next draw of the
scored generator, with the replacement reported. `draws` refuses the scored seed `20261105`:
drawing the scored set is not built (lines 37 and 39; flag T2G-F6).
"""

import json
from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass
from itertools import count, islice
from typing import Any

import numpy as np

FAMILIES = ("recon.faulted", "testgen.mutant")  # T2 lines 5-7; vocab/task_class.yaml
SCORED_SEED, SCORED_N = 20261105, 200  # T2 lines 30 and 37
DEV_SEED, DEV_N = 20261026, 10  # T2 line 38

Draw = Callable[[np.random.Generator], bytes]


class DrawError(RuntimeError):
    """A family generator could not draw an item. The message names no item content (line 39)."""


class ScoredSeedError(ValueError):
    """The scored seed was passed; scored items are not drawn by this module (T2 lines 37, 39)."""


@dataclass(frozen=True)
class Replacement:
    """Line 38's report: the item at `position` (draw `replaced`) became draw `replacement`."""

    position: int
    replaced: int
    replacement: int


def item_bytes(item: Mapping[str, Any]) -> bytes:
    """An item's generator output bytes: canonical ASCII JSON, no trailing newline (T2G-F4)."""
    return json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "ascii"
    )


def draws(draw: Draw, seed: int) -> Iterator[bytes]:
    """The family's item stream at `seed`: draw 0, 1, 2, ... from one generator (COMMON §2)."""
    if seed == SCORED_SEED:
        raise ScoredSeedError(f"seed {seed} is T2's scored seed; drawing scored items is not built")
    return _stream(draw, np.random.default_rng(seed))


def _stream(draw: Draw, rng: np.random.Generator) -> Iterator[bytes]:
    """Draw 0, 1, 2, ...; a DrawError keeps its type and gains only the position (n-1)."""
    for position in count():
        try:
            yield draw(rng)
        except DrawError as exc:
            raise type(exc)(f"{exc}; position {position}") from None


def draw_items(draw: Draw, seed: int, n: int) -> list[bytes]:
    """The first n items of the stream at `seed`."""
    return list(islice(draws(draw, seed), n))


def dev_set(draw: Draw) -> list[bytes]:
    """The family's development set: its first 10 draws at seed `20261026` (T2 line 38)."""
    return draw_items(draw, DEV_SEED, DEV_N)


def replace_dev_duplicates(
    stream: Iterator[bytes], n: int, dev: Collection[bytes]
) -> tuple[list[bytes], list[Replacement]]:
    """The first n draws of `stream`, each one identical to a development item replaced (line 38).

    Positions are taken in order, and each replacement is the next draw not yet used. A
    replacement that is itself identical to a development item is replaced again: it is then a
    scored item identical to a development item. Scored items identical to each other are kept;
    T2 does not address them (flag T2G-F5). Draws are numbered from 0.
    """
    numbered = enumerate(stream)
    picked = list(islice(numbered, n))
    if len(picked) < n:
        raise ValueError(f"the stream gave {len(picked)} draws, not {n}")
    known = frozenset(dev)
    replacements: list[Replacement] = []
    for position in range(n):
        while picked[position][1] in known:
            following = next(numbered, None)
            if following is None:
                raise ValueError("the stream ran out while replacing development duplicates")
            replacements.append(Replacement(position, picked[position][0], following[0]))
            picked[position] = following
    return [item for _, item in picked], replacements
