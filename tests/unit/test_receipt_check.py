"""`docs/kit/receipt-check.md` (`docs/gate/kit-and-audit.md`, B3): the page's script and shell
pipeline recompute a real receipt. IDs RC-01..RC-07. All data is synthetic."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from bindline.cli import main

REPO = Path(__file__).resolve().parents[2]
QS = REPO / "examples" / "quickstart"
PAGE = (REPO / "docs" / "kit" / "receipt-check.md").read_text(encoding="utf-8")
SCRIPT = re.search(r"```python\n(.*?)```", PAGE, re.DOTALL)
PIPELINE = re.search(r"```sh\n(\{ head .*?)\n```", PAGE, re.DOTALL)


def gate_run(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    plan, cards, rules = tmp_path / "plan.csv", tmp_path / "cards", tmp_path / "rules"
    shutil.copy(QS / "plan.csv", plan)
    shutil.copytree(QS / "cards", cards)
    shutil.copytree(QS / "rules", rules)
    out = tmp_path / "out"
    args = ["check", str(plan), "--cards", str(cards), "--rules", str(rules), "--as-of",
            "2026-12-01T00:00:00Z", "--out", str(out)]  # fmt: skip
    assert main(args) == 20
    return plan, cards, rules, out


def check(tmp_path: Path, *paths: Path) -> subprocess.CompletedProcess[str]:
    assert SCRIPT is not None
    script = tmp_path / "check_receipt.py"
    script.write_text(SCRIPT[1], encoding="utf-8")
    return subprocess.run(  # noqa: S603 - this interpreter, the page's own script
        [sys.executable, "-I", str(script), *map(str, paths)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip


def test_rc01_the_page_script_matches_a_real_receipt(tmp_path: Path) -> None:
    found = check(tmp_path, *gate_run(tmp_path))
    assert (found.returncode, found.stdout.strip()) == (0, "MATCH")


@pytest.mark.parametrize(
    ("target", "says"),
    [("cards/C-0001.json", "MISMATCH cards/C-0001.json"),
     ("out/blocked_claims.csv", "MISMATCH blocked_claims.csv"),
     ("rules/fpa.toml", "MISMATCH rules/fpa.toml")],
)  # fmt: skip
def test_rc02_the_script_names_what_changed(tmp_path: Path, target: str, says: str) -> None:
    paths = gate_run(tmp_path)
    with (tmp_path / target).open("a", encoding="utf-8") as f:
        f.write("\n")
    found = check(tmp_path, *paths)
    assert found.returncode == 1
    assert says in found.stdout.splitlines()
    assert ("MISMATCH run_id" in found.stdout) == (not target.startswith("out/"))


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="needs sha256sum")
def test_rc03_the_shell_pipeline_gives_the_plan_hash(tmp_path: Path) -> None:
    assert PIPELINE is not None
    plan, _, _, out = gate_run(tmp_path)
    bash = shutil.which("bash") or "/bin/bash"
    found = subprocess.run(  # noqa: S603 - the page's own fixed pipeline
        [bash, "-c", PIPELINE[1]], cwd=plan.parent, capture_output=True, text=True, check=True
    )
    receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))
    assert found.stdout.split()[0] == receipt["inputs"]["plan (canonical)"]


def test_rc04_a_missing_output_or_a_changed_run_id_column_is_a_mismatch(tmp_path: Path) -> None:
    paths = gate_run(tmp_path)
    out = paths[3]
    table = out / "blocked_claims.csv"
    table.write_text(table.read_text(encoding="utf-8").replace(",", ";", 1), encoding="utf-8")
    assert "MISMATCH blocked_claims.csv" in check(tmp_path, *paths).stdout
    (out / "blocked_claims.html").unlink()
    found = check(tmp_path, *paths)
    assert found.returncode == 1
    assert "MISMATCH blocked_claims.html" in found.stdout.splitlines()


def test_rc05_an_edit_with_its_hash_rewritten_still_matches_as_the_page_warns(
    tmp_path: Path,
) -> None:
    paths = gate_run(tmp_path)
    out = paths[3]
    table = out / "blocked_claims.csv"
    table.write_bytes(table.read_bytes().replace(b"BLOCK", b"FLAG", 1))
    receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))
    receipt["outputs"]["blocked_claims.csv"] = hashlib.sha256(table.read_bytes()).hexdigest()
    (out / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    assert check(tmp_path, *paths).stdout.strip() == "MATCH"  # why the receipt's custody matters
    assert "The receipt is not signed" in PAGE


def test_rc06_a_rerun_into_an_empty_folder_reproduces_the_report(tmp_path: Path) -> None:
    plan, cards, rules, out = gate_run(tmp_path)
    again = tmp_path / "recheck"
    args = ["check", str(plan), "--cards", str(cards), "--rules", str(rules), "--as-of",
            "2026-12-01T00:00:00Z", "--out", str(again)]  # fmt: skip
    assert main(args) == 20
    for name in ("blocked_claims.csv", "blocked_claims.html"):
        assert (again / name).read_bytes() == (out / name).read_bytes()


def test_rc07_a_line_break_inside_a_cell_is_no_false_mismatch(tmp_path: Path) -> None:
    plan, cards, rules, out = gate_run(tmp_path)
    fpa = rules / "fpa.toml"
    text = fpa.read_text(encoding="utf-8")
    fpa.write_text(text.replace('citation = "Example AI-savings policy (replace with yours)"',
                                'citation = "Example policy,\\nsection 2\\u2028note"'),
                   encoding="utf-8")  # fmt: skip
    shutil.rmtree(out)
    args = ["check", str(plan), "--cards", str(cards), "--rules", str(rules), "--as-of",
            "2026-12-01T00:00:00Z", "--out", str(out)]  # fmt: skip
    assert main(args) == 20
    found = check(tmp_path, plan, cards, rules, out)
    assert (found.returncode, found.stdout.strip()) == (0, "MATCH")
    html = out / "blocked_claims.html"
    html.write_text(html.read_text(encoding="utf-8").replace("Run ", "Run x"), encoding="utf-8")
    assert "MISMATCH blocked_claims.html" in check(tmp_path, plan, cards, rules, out).stdout
