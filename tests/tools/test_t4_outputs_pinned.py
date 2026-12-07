"""The quickstart's outputs are still the ones T4 scored (ADR-0038, "T4 stays true"). ID TT-10.

T4's result of record holds only for the outputs its runner hashed at the freeze commit
`b0e8ba3` (`data-manifests/t4/20261203T235237Z-runner.json`). Red-team R-5 was exactly a gate
change that landed after T4's run, so a later change could silently leave the scored result
describing outputs the product no longer writes. This test runs the README's quickstart command
in process, from the repository root, writing only under pytest's `tmp_path`, hashes every output
file as the runner does (`tools.t4.run.hashes`) and requires the receipt's hashes.

A failure means the release candidate no longer writes what T4 timed: it needs a T4 re-run, a
scored run on Jeff's Y (ADR-0038). It does not mean this test or the receipt should be edited.
"""

import contextlib
import json
from pathlib import Path

from tools.t4 import run

from bindline.cli import main as bindline

REPO = Path(__file__).resolve().parents[2]
RECEIPT = REPO / "data-manifests" / "t4" / "20261203T235237Z-runner.json"
RERUN = (
    "the quickstart's outputs differ from T4's runner receipt at b0e8ba3 "
    f"({RECEIPT.relative_to(REPO).as_posix()}): per ADR-0038 ('T4 stays true') the release "
    "candidate needs a T4 re-run, a scored run on Jeff's Y; do not edit this test or the receipt"
)


def test_tt10_quickstart_output_hashes_equal_the_t4_runner_receipt(tmp_path: Path) -> None:
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    expected = receipt["runs"][0]["files"]
    assert all(r["files"] == expected for r in receipt["runs"]), RERUN
    assert set(run.REQUIRED) <= set(expected), RERUN

    argv = run.command((REPO / "README.md").read_text(encoding="utf-8"))
    assert " ".join(argv) == receipt["command"], RERUN  # the README command T4 ran
    out = tmp_path / "out"
    with contextlib.chdir(REPO):  # the command's paths are relative to the repository root
        bindline(run.with_out(argv, out)[3:])  # drop `uv run bindline`, as T4's tests do
    assert run.hashes(out) == expected, RERUN
