"""Tests for tools/t2/recon.py and the recon reconciler in tools/t2/adjudicate.py, IDs R-01..R-10.

They check the `recon.faulted` design (docs/t2/generator-design.md, T2G-F1, F2 and F4). Seeds are
test-only: no test draws at T2's development seed or its scored seed (T2 lines 37-39).
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from tools.t2 import adjudicate as adj
from tools.t2 import items, recon

REPO = Path(__file__).resolve().parents[2]
SEEDS = range(300)
ROW = re.compile(r"^R(\d{4}),2026-01-(\d{2}),([a-z]+),(\d{1,4})\.(\d{2})$")


def item(seed: int) -> dict[str, Any]:
    return cast("dict[str, Any]", json.loads(recon.draw(np.random.default_rng(seed))))


def fields(row: str) -> tuple[int, int, str, int]:
    m = ROW.fullmatch(row)
    assert m is not None, row
    return int(m[1]), int(m[2]), m[3], int(m[4]) * 100 + int(m[5])


def amount_fault(old: str, new: str) -> bool:
    """Two adjacent unequal digits swapped, or one digit changed (T2G-F1), same length."""
    if len(old) != len(new):
        return False
    diff = [i for i in range(len(old)) if old[i] != new[i]]
    if len(diff) == 1:
        return True
    if len(diff) != 2 or diff[1] != diff[0] + 1:
        return False
    i = diff[0]
    return old[i] == new[i + 1] and old[i + 1] == new[i]


class OnlyIntegers:
    """A generator offering `integers` only (T2G-F6: the draws use `rng.integers` alone)."""

    def __init__(self, seed: int) -> None:
        self._rng = np.random.default_rng(seed)

    def integers(self, *args: Any, **kwargs: Any) -> Any:
        return self._rng.integers(*args, **kwargs)


def test_r01_item_bytes_are_canonical_ascii_json_with_the_five_fields() -> None:
    for seed in range(50):
        raw = recon.draw(np.random.default_rng(seed))
        obj = json.loads(raw)
        assert raw == items.item_bytes(obj)
        assert raw == json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")
        assert not raw.endswith(b"\n")
        assert sorted(obj) == ["family", "kind", "reference", "set_a", "set_b"]
        assert obj["family"] == recon.FAMILY == items.FAMILIES[0]
        assert all(isinstance(row, str) for row in obj["set_a"] + obj["set_b"])


def test_r02_set_a_has_12_to_24_distinct_records_and_every_row_is_well_formed() -> None:
    sizes = set()
    for seed in SEEDS:
        obj = item(seed)
        rows = [fields(row) for row in obj["set_a"]]
        sizes.add(len(rows))
        ids = [rid for rid, *_ in rows]
        assert len(set(ids)) == len(ids)
        for rid, day, account, cents in rows + [fields(row) for row in obj["set_b"]]:
            assert 1000 <= rid <= 9999
            date(2026, 1, day)
            assert account in recon.ACCOUNTS
            assert 100 <= cents <= 999_999
    assert sizes == set(range(12, 25))


def test_r03_the_reconciler_finds_exactly_the_reference_for_every_kind() -> None:
    kinds: Counter[str] = Counter()
    for seed in SEEDS:
        obj = item(seed)
        kinds[obj["kind"]] += 1
        assert obj["reference"].split(" ")[0] == obj["kind"]
        assert adj.recon_differences(obj["set_a"], obj["set_b"]) == [obj["reference"]]
    assert set(kinds) == set(recon.KINDS)


def test_r04_apart_from_the_fault_b_is_a_in_a_drawn_order() -> None:
    reordered = 0
    for seed in SEEDS:
        obj = item(seed)
        a, b = Counter(obj["set_a"]), Counter(obj["set_b"])
        kind, rid = obj["reference"].split(" ")
        target = [row for row in obj["set_a"] if row.startswith(rid + ",")]
        if kind == "missing":
            assert a - b == Counter(target)
            assert not b - a
        elif kind == "duplicate":
            assert b - a == Counter(target)
            assert not a - b
        else:
            assert a - b == (Counter() if kind == "extra" else Counter(target))
            assert len(b - a) == 1
            assert next(iter(b - a)).startswith(rid + ",")
        ids_a = [row.split(",")[0] for row in obj["set_a"]]
        ids_b = [r.split(",")[0] for r in obj["set_b"] if r.split(",")[0] in ids_a]
        reordered += [i for i in ids_a if i in ids_b] != list(dict.fromkeys(ids_b))
    assert reordered > len(SEEDS) * 0.9


def test_r05_each_fault_changes_its_field_as_designed() -> None:
    for seed in SEEDS:
        obj = item(seed)
        kind, rid = obj["reference"].split(" ")
        if kind not in ("amount", "date", "account"):
            continue
        (old,) = [fields(r) for r in obj["set_a"] if r.startswith(rid + ",")]
        (new,) = [fields(r) for r in obj["set_b"] if r.startswith(rid + ",")]
        if kind == "date":
            assert 1 <= abs(new[1] - old[1]) <= 3
            assert new[2:] == old[2:]
        elif kind == "account":
            assert new[2] != old[2]
            assert new[2] in recon.ACCOUNTS
            assert new[1] == old[1]
        else:
            assert new[:3] == old[:3]
            assert amount_fault(str(old[3]), str(new[3]))


@pytest.mark.parametrize("cents", [100, 111_111, 909, 999_999, 120_000])
def test_r06_amount_faults_stay_in_range_and_need_no_swappable_pair(cents: int) -> None:
    for seed in range(40):
        new = recon.mutate_amount(np.random.default_rng(seed), cents)
        assert 100 <= new <= 999_999
        assert amount_fault(str(cents), str(new))


def test_r07_the_draw_uses_rng_integers_only_and_repeats() -> None:
    for seed in range(20):
        expected = recon.draw(np.random.default_rng(seed))
        assert recon.draw(cast("np.random.Generator", OnlyIntegers(seed))) == expected
        assert recon.draw(np.random.default_rng(seed)) == expected


def test_r08_the_bytes_do_not_depend_on_the_hash_seed() -> None:
    code = (
        "import numpy as np\nfrom tools.t2 import recon\n"
        "print(','.join(recon.draw(np.random.default_rng(s)).hex() for s in range(20)))"
    )
    outs = set()
    for hash_seed in ("1", "2"):
        env = {**os.environ, "PYTHONHASHSEED": hash_seed}
        run = subprocess.run(  # noqa: S603 - this interpreter, test-built arguments
            [sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True, check=True
        )
        outs.add(run.stdout)
    here = ",".join(recon.draw(np.random.default_rng(s)).hex() for s in range(20))
    assert outs == {(here + "\n").encode()}


A1 = "R1001,2026-01-05,rent,12.50"
A2 = "R1002,2026-01-06,cash,9.99"


@pytest.mark.parametrize(
    ("set_b", "expected"),
    [
        ([A2, A1], []),
        ([A2], ["missing R1001"]),
        ([A1, A2, "R5000,2026-01-01,fees,1.00"], ["extra R5000"]),
        ([A1, A2, A1], ["duplicate R1001"]),
        ([A1, "R1002,2026-01-06,cash,9.90"], ["amount R1002"]),
        ([A1, "R1002,2026-01-07,cash,9.99"], ["date R1002"]),
        ([A1, "R1002,2026-01-06,fees,9.99"], ["account R1002"]),
        ([A1, "R1002,2026-01-07,fees,9.99"], ["account R1002", "date R1002"]),
        ([A1, A2, "R1002,2026-01-06,fees,9.99"], ["account R1002", "duplicate R1002"]),
        ([A1, "R1002,2026-01-06,cash"], ["malformed R1002", "missing R1002"]),
        ([A1, A2 + ",x"], ["malformed R1002", "missing R1002"]),
    ],
)
def test_r09_the_reconciler_matches_by_id_and_lists_every_difference(
    set_b: list[str], expected: list[str]
) -> None:
    assert adj.recon_differences([A1, A2], set_b) == expected


GOLDEN = (  # SHA-256 of the item bytes at test seeds 0-4, pinned at PR-31b (Fable m-2 on #52)
    "c095a13e5d9bb5218d7d6203c648b5688a5f3437e4001294d26f2604411fbc5e",
    "418b05e526a9d916af2132104fe6c995e3cde23e965ee5548910fe1640e1a717",
    "ec0676b9e025985ba4759e011366d8013aa241f2c82aeb40763c3231258edd23",
    "52db21f828cc0a7f1b65ba4b62d0432a27ff0eef5d824430eaad4f23831ed3f2",
    "0ee4cf913d9f1aaef5271a2c79a565e2eedb6ff602b7cb44ec362069e9bb6294",
)


def test_r10_the_bytes_at_test_seeds_are_pinned() -> None:
    """A change to the draw order or to any rule changes these; update them only on purpose."""
    drawn = [hashlib.sha256(recon.draw(np.random.default_rng(s))).hexdigest() for s in range(5)]
    assert tuple(drawn) == GOLDEN
