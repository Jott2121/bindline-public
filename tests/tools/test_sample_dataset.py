"""The synthetic sample dataset `examples/sample/` (ADR-0038, stage 16, S16-3). IDs SD-01..SD-04.

The expected outcomes come from `docs/t6/t6i-generator-design.md` (Expected actions): classes 1 to 3
and 5 to 7 expect BLOCK, class 4 expects FLAG (K3 fired, ADR-0026), class 8 expects a refusal that
names the offending row, and a clean plan passes with exit 0 and no line. They are written here,
not read off the gate's output. Development seeds only: 4601 to 4642."""

import csv
import json
from pathlib import Path

import pytest
from tools.sample import regenerate as sample

from bindline.cli import main

SAMPLE = Path(__file__).resolve().parents[2] / "examples" / "sample"
AS_OF = "2027-01-15T00:00:00Z"
KEYS = ("bu", "region", "work_stream", "job_family", "quarter")
# seed -> (class, expected action, exit code). Exit codes: 0 pass, 10 FLAG, 20 BLOCK, 30 refuse.
EXPECTED = {
    4601: (1, "BLOCK", 20),
    4606: (2, "BLOCK", 20),
    4611: (3, "BLOCK", 20),
    4616: (4, "FLAG", 10),
    4621: (5, "BLOCK", 20),
    4626: (6, "BLOCK", 20),
    4631: (7, "BLOCK", 20),
    4636: (8, "REFUSE", 30),
    4641: (0, "PASS", 0),
    4642: (0, "PASS", 0),
}


def tree(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()
    }


def test_sd01_seeds_are_the_ten_listed() -> None:
    """No seed outside the ten, and the committed list matches the script's."""
    listed = [int(s) for s in (SAMPLE / "seeds.txt").read_text("utf-8").split()]
    assert listed == list(EXPECTED) == list(sample.SEEDS)
    assert {p.name for p in SAMPLE.iterdir() if p.is_dir()} == {
        *map(str, EXPECTED), "cards", "rules"}  # fmt: skip


def test_sd02_regeneration_equals_committed_files(tmp_path: Path) -> None:
    """The committed dataset cannot drift from its seeds, the generator, the cards and rules."""
    dest = tmp_path / "sample"
    dest.mkdir()
    (dest / "seeds.txt").write_bytes((SAMPLE / "seeds.txt").read_bytes())
    sample.regenerate(dest)
    assert (SAMPLE / "DATA_CARD.md").is_file()
    committed = {k: v for k, v in tree(SAMPLE).items() if k != "DATA_CARD.md"}
    assert tree(dest) == committed


@pytest.mark.parametrize("seed", list(EXPECTED))
def test_sd03_truth_matches_design_table(seed: int) -> None:
    kind, action, _ = EXPECTED[seed]
    truth = json.loads((SAMPLE / str(seed) / "truth.json").read_text("utf-8"))
    assert (truth["seed"], truth["class"], truth["expected"]) == (seed, kind, action)


@pytest.mark.parametrize("seed", list(EXPECTED))
def test_sd04_bindline_check_gives_the_designed_verdict(
    seed: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kind, action, want_code = EXPECTED[seed]
    folder = SAMPLE / str(seed)
    truth = json.loads((folder / "truth.json").read_text("utf-8"))
    out = tmp_path / "out"
    args = ["check", str(folder / "plan.csv"), "--cards", str(SAMPLE / "cards"),
            "--rules", str(SAMPLE / "rules"), "--as-of", AS_OF, "--out", str(out)]  # fmt: skip
    code = main(args)
    said = capsys.readouterr().out
    assert code == want_code, said
    if action == "REFUSE":  # a non-zero exit naming the offending row
        assert any(f"REFUSE line {n} column claim_owner" in said for n in truth["lines"]), said
        return
    lines: list[dict[str, str]] = []
    if (out / "blocked_claims.csv").exists():
        with (out / "blocked_claims.csv").open(encoding="utf-8") as f:
            lines = list(csv.DictReader(f))
    cited = [(r["severity"], tuple(r[k] for k in KEYS)) for r in lines]
    if action == "PASS":
        assert kind == 0
        assert cited == []
        return
    planted = {tuple(p) for p in truth["planted"]}
    assert any(s == action and k in planted for s, k in cited), cited
    assert all(k in planted for s, k in cited if s == "BLOCK"), cited  # no false block
