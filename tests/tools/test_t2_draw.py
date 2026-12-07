"""Tests for tools/t2/draw.py, IDs D-01..D-05 (T2 lines 37-39; T2G-F4, F5; Fable n-2).

D-03 regenerates the committed development set at T2's development seed, which is the set's
purpose (line 38: development items are for the smoke test and prompt and harness work). No test
draws at the scored seed.
"""

import csv
import hashlib
import json
from pathlib import Path

import pytest
from tools.t2 import draw, items

REPO = Path(__file__).resolve().parents[2]
COMMITTED = REPO / "data-manifests" / "t2" / "dev"


def test_d01_the_generator_version_hashes_the_code_not_its_docstrings(tmp_path: Path) -> None:
    version = draw.generator_version()
    assert len(version) == 64
    assert draw.generator_version() == version
    names = [path.name for path in draw.GENERATOR_FILES]
    assert names == ["items.py", "recon.py", "templates.py", "testgen.py"]
    copies = []
    for path in draw.GENERATOR_FILES:
        copy = tmp_path / path.name
        copy.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        copies.append(copy)
    assert draw.generator_version(copies) == version
    recon = copies[1]
    text = recon.read_text(encoding="utf-8")
    recon.write_text(
        text.replace('"""T2 `recon.faulted`', '"""Edited. T2 `recon.faulted`', 1), encoding="utf-8"
    )
    recon.write_text(recon.read_text(encoding="utf-8") + "\n# a comment\n", encoding="utf-8")
    assert draw.generator_version(copies) == version
    recon.write_text(
        text.replace("N_MIN, N_MAX = 12, 24", "N_MIN, N_MAX = 12, 25"), encoding="utf-8"
    )
    assert draw.generator_version(copies) != version


def test_d02_a_dev_draw_writes_the_items_their_listing_and_the_version(tmp_path: Path) -> None:
    out = draw.write_dev(tmp_path, seed=7)
    assert out.parent == tmp_path
    assert out.name == draw.generator_version()[:12]
    lines = (out / "dev-items.jsonl").read_bytes().split(b"\n")
    assert lines[-1] == b""
    raw = lines[:-1]
    assert len(raw) == 2 * items.DEV_N
    families = [json.loads(r)["family"] for r in raw]
    assert families == [items.FAMILIES[0]] * items.DEV_N + [items.FAMILIES[1]] * items.DEV_N
    text = (out / "dev-items.csv").read_bytes()
    assert text.endswith(b"\n")
    assert b"\r" not in text
    rows = list(csv.DictReader(text.decode("utf-8").splitlines()))
    assert list(rows[0]) == ["item_id", "draw", "sha256", "replaced_draws"]
    for i, (row, item) in enumerate(zip(rows, raw, strict=True)):
        family, position = items.FAMILIES[i // items.DEV_N], i % items.DEV_N
        assert row["item_id"] == f"{family}:dev:{position:03d}"
        assert row["draw"] == str(position)
        assert row["sha256"] == hashlib.sha256(item).hexdigest()
        assert row["replaced_draws"] == ""
    meta = json.loads((out / "generator.json").read_text(encoding="utf-8"))
    assert meta["version"] == draw.generator_version()
    assert meta["seed"] == 7
    assert sorted(meta["files"]) == ["items.py", "recon.py", "templates.py", "testgen.py"]


def test_d03_the_committed_dev_set_is_this_generators_draw_at_the_dev_seed(tmp_path: Path) -> None:
    current = COMMITTED / draw.generator_version()[:12]
    assert current.is_dir(), "the generator changed: draw and commit its development set (n-2)"
    fresh = draw.write_dev(tmp_path)
    for name in ("dev-items.jsonl", "dev-items.csv", "generator.json"):
        assert (current / name).read_bytes() == (fresh / name).read_bytes()


def test_d04_line_38_compares_against_every_versions_dev_items(tmp_path: Path) -> None:
    a = draw.write_dev(tmp_path, seed=7)
    b = tmp_path / "older"
    b.mkdir()
    (b / "dev-items.jsonl").write_bytes(b'{"x":1}\n')
    union = draw.all_dev_items(tmp_path)
    assert b'{"x":1}' in union
    assert set((a / "dev-items.jsonl").read_bytes().split(b"\n")[:-1]) <= union
    assert len(union) == 2 * items.DEV_N + 1


def test_d05_the_scored_seed_is_refused() -> None:
    with pytest.raises(items.ScoredSeedError):
        draw.write_dev(Path("/nonexistent"), seed=items.SCORED_SEED)
