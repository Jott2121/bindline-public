"""Tests for tools/t2 (T2 item stream and adjudication rules), IDs T-01..T-09.

The draws here are a test-only toy, not a T2 item. Seeds are
test-only, apart from the development seed in T-03 (structure only). The scored seed is only
passed to show that it is refused before any draw (T-04)."""

import re
from pathlib import Path

import numpy as np
import pytest
from tools.t2 import adjudicate as adj
from tools.t2 import items

REPO = Path(__file__).resolve().parents[2]


def toy(rng: np.random.Generator) -> bytes:
    """A test-only draw: one byte from {0, 1, 2}, so duplicates are common."""
    return rng.integers(0, 3, size=1).astype(np.uint8).tobytes()


def wide(rng: np.random.Generator) -> bytes:
    return rng.integers(0, 2**63, size=1).tobytes()


def poison(_rng: np.random.Generator) -> bytes:
    raise AssertionError("drawn")


def test_t01_families_seeds_and_sizes_match_the_frozen_text() -> None:
    t2 = (REPO / "prereg/T2-common-mode.md").read_text(encoding="utf-8")
    vocab = (REPO / "vocab/task_class.yaml").read_text(encoding="utf-8")
    defined = re.findall(r"^  - `([a-z.]+)`: [a-z ]+\. ", t2, re.MULTILINE)  # lines 6-7
    assert tuple(defined) == items.FAMILIES
    assert all(f"- id: {family}\n" in vocab for family in items.FAMILIES)
    assert f"N = {items.SCORED_N} scored items" in t2
    assert f"{items.SCORED_N} items per task family, drawn by" in t2
    assert f"generator with seed `{items.SCORED_SEED}`" in t2
    assert f"{items.DEV_N} items per task family" in t2
    assert f"drawn with seed `{items.DEV_SEED}`" in t2


def test_t02_the_stream_is_one_default_rng_drawn_in_order() -> None:
    rng = np.random.default_rng(7)
    expected = [wide(rng) for _ in range(5)]
    assert items.draw_items(wide, 7, 5) == expected
    assert items.draw_items(wide, 7, 3) == expected[:3]
    assert items.draw_items(wide, 8, 5) != expected


def test_t03_the_dev_set_is_the_first_ten_draws_at_the_dev_seed() -> None:
    dev = items.dev_set(wide)
    assert len(dev) == items.DEV_N
    assert dev == items.draw_items(wide, items.DEV_SEED, items.DEV_N)


def test_t04_the_scored_seed_is_refused_before_any_draw() -> None:
    with pytest.raises(items.ScoredSeedError):
        items.draws(poison, items.SCORED_SEED)
    with pytest.raises(items.ScoredSeedError):
        items.draw_items(poison, items.SCORED_SEED, 1)


def test_t05_a_dev_duplicate_is_replaced_by_the_next_draw_and_reported() -> None:
    stream = iter([b"a", b"x", b"b", b"x", b"c", b"y", b"d"])
    picked, replaced = items.replace_dev_duplicates(stream, 3, {b"x", b"y"})
    assert picked == [b"a", b"c", b"b"]
    assert replaced == [items.Replacement(1, 1, 3), items.Replacement(1, 3, 4)]
    assert next(stream) == b"y"  # draws after the last replacement are not consumed
    assert items.replace_dev_duplicates(iter([b"a", b"a"]), 2, set()) == ([b"a", b"a"], [])


def test_t06_a_short_stream_fails() -> None:
    with pytest.raises(ValueError, match="gave 1 draws"):
        items.replace_dev_duplicates(iter([b"a"]), 2, set())
    with pytest.raises(ValueError, match="ran out"):
        items.replace_dev_duplicates(iter([b"a", b"x"]), 2, {b"x"})


def test_t07_on_a_seeded_stream_no_dev_item_survives_and_the_result_repeats() -> None:
    dev = set(items.draw_items(toy, 11, 2))
    first = items.replace_dev_duplicates(items.draws(toy, 12), 20, dev)
    assert len(first[0]) == 20
    assert not dev & set(first[0])
    assert first[1]
    assert first == items.replace_dev_duplicates(items.draws(toy, 12), 20, dev)


def test_t08_recon_correct_only_on_an_exact_match_and_errors_are_wrong_or_unparseable() -> None:
    assert adj.recon_faulted("F", "F") == "correct"
    assert adj.recon_faulted("f", "F") == "wrong"
    assert adj.recon_faulted("F ", "F") == "wrong"
    assert adj.recon_faulted(None, "F") == "unparseable"
    assert [adj.error(o) for o in ("correct", "wrong", "unparseable")] == [0, 1, 1]


def test_t09_testgen_needs_pass_on_original_and_fail_on_mutant_and_bad_references_go() -> None:
    both = (True, False)
    table = {(o, m): adj.testgen_mutant(adj.SuiteRuns(o, m)) for o in both for m in both}
    assert table == {
        (True, True): "wrong",
        (True, False): "correct",
        (False, True): "wrong",
        (False, False): "wrong",
    }
    assert adj.testgen_mutant(None) == "unparseable"
    outcomes: dict[str, adj.Outcome] = {"i2": "wrong", "i1": "unparseable", "i0": "correct"}
    assert adj.excluded(outcomes) == ["i1", "i2"]
