"""T2 adjudication hardening, IDs TH-01..TH-10 (Fable's deep dive, area 4, findings 9, 11, 13).

TH-01 is the fix for finding 9: a correct test that leaves a partial line on stdout passed nowhere,
because the runner's verdict merged into it. The rest pin what single-line mutants survived: the
verdict needs exit 0, the whole last line, and only the last line; the sandbox clears the
environment and runs Python with -P -s -S; the parser's unterminated block, relative import and
keyword-only test arguments; the 3.12 guard at parse time; and the smoke test's full-hash pin
check, development item 000 and a fault after a scorable record. Hand-written suites only.
"""

import contextlib
import hashlib
import json
import sys
from pathlib import Path

import pytest
from tools.t2 import adjudicate as adj
from tools.t2 import local, sandbox, smoke

SUBJECT = "def tally(xs):\n    return len(xs)\n"
needs_sandbox = pytest.mark.skipif(not sandbox.available(), reason="the sandbox cannot start here")


def suite(*lines: str, head: str = "") -> str:
    body = "".join(f"    {line}\n" for line in lines)
    return f"import os, sys\nfrom subject import tally\n{head}\n\ndef test_one():\n{body}"


@needs_sandbox
@pytest.mark.parametrize(
    "line",
    [
        "print('x', end='')",
        "sys.stdout.write('.')",
        "sys.stdout = open(os.devnull, 'w')",
        # each kills one runner mutant (Fable on #152): __stdout__ left unflushed, a flush that
        # raises not suppressed, and a replacement stdout on descriptor 1 left unflushed
        "sys.__stdout__.write('.'); sys.stdout = open(os.devnull, 'w')",
        "sys.stdout = open(os.devnull, 'w'); sys.stdout.close()",
        "sys.stdout = open(1, 'w', closefd=False); sys.stdout.write('.')",
    ],
)
def test_th01_a_correct_test_that_leaves_a_partial_line_still_passes(line: str) -> None:
    assert sandbox.run_suite(SUBJECT, suite(line, "assert tally([1, 2]) == 2"))


@needs_sandbox
def test_th02_the_verdict_counts_only_with_exit_0() -> None:
    late = "import atexit; atexit.register(lambda: os._exit(3))"
    assert not sandbox.run_suite(SUBJECT, suite(late, "assert tally([]) == 0"))


@needs_sandbox
@pytest.mark.parametrize("text", ["ok 1x", "ok 3\\nnot ok"])
def test_th03_only_a_whole_last_ok_line_passes(text: str) -> None:
    """A test that prints a near-verdict and ends the process itself: the last line decides."""
    ended = f"print('{text}', flush=True); os._exit(0)"
    assert not sandbox.run_suite(SUBJECT, suite(ended))


@needs_sandbox
@pytest.mark.parametrize(
    "line",
    [
        "assert set(os.environ) <= {'PYTHONHASHSEED', 'PWD', 'LC_CTYPE'}",  # --clearenv
        "assert sys.flags.safe_path and sys.flags.no_user_site and sys.flags.no_site",  # -P -s -S
    ],
)
def test_th04_the_sandbox_clears_the_environment_and_isolates_python(line: str) -> None:
    assert sandbox.run_suite(SUBJECT, suite(line))


def block(body: str) -> str:
    return f"```python\n{body}```\n"


def test_th05_an_unterminated_block_after_a_complete_one_is_unparseable() -> None:
    good = "from subject import tally\n\n\ndef test_a():\n    assert tally([]) == 0\n"
    assert adj.parse_testgen(block(good)) == good
    assert adj.parse_testgen(block(good) + "```python\nx = 1\n") == adj.Unparseable("format")


@pytest.mark.parametrize(
    "body",
    [
        "from .subject import tally\n\n\ndef test_a():\n    assert tally([]) == 0\n",
        "from subject import tally\n\n\ndef test_a(*, n=0):\n    assert tally([]) == n\n",
    ],
)
def test_th06_a_relative_import_or_a_keyword_only_argument_is_unparseable(body: str) -> None:
    assert adj.parse_testgen(block(body)) == adj.Unparseable("format")


def test_th07_testgen_answers_are_parsed_only_on_python_312(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "version_info", (3, 13, 0, "final", 0))
    with pytest.raises(adj.InterpreterError):
        adj.parse_testgen(block("def test_a():\n    pass\n"))


def test_th08_the_pin_check_compares_the_whole_hash(tmp_path: Path) -> None:
    (tmp_path / "m.gguf").write_bytes(b"weights")
    digest = hashlib.sha256(b"weights").hexdigest()
    near = digest[:-1] + ("0" if digest[-1] != "0" else "1")
    with pytest.raises(smoke.PinMismatchError):
        smoke.check_model(tmp_path, {"file": "m.gguf", "sha256": near})


def smoke_main(tmp: Path, monkeypatch: pytest.MonkeyPatch, fault_after: int | None) -> dict:  # type: ignore[type-arg]
    """smoke.main with no model and no sandbox: run_item records the item it was given."""
    calls: list[str] = []

    def run_item(family: str, raw: bytes, _chat: object) -> dict[str, object]:
        if fault_after is not None and len(calls) >= fault_after:
            raise sandbox.HarnessFaultError("bwrap died")
        calls.append(family)
        return {"sha256": hashlib.sha256(raw).hexdigest(), "scorable": True}

    monkeypatch.setattr(sandbox, "available", lambda: True)
    monkeypatch.setattr(local, "pins", lambda: {"models": [{"id": "m"}]})
    monkeypatch.setattr(smoke, "check_model", lambda _dir, _pin: tmp)
    monkeypatch.setattr(local, "serve", lambda *_a: contextlib.nullcontext("http://x"))
    monkeypatch.setattr(smoke, "run_item", run_item)
    monkeypatch.setattr(smoke, "ROOT", tmp)
    smoke.main(["--models", str(tmp), "--server", str(tmp)])
    (receipt,) = (tmp / "data-manifests" / "t2" / "smoke").glob("*.json")
    body: dict = json.loads(receipt.read_text(encoding="utf-8"))  # type: ignore[type-arg]
    return body


def test_th09_the_smoke_test_runs_development_item_000_of_each_family(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = smoke_main(tmp_path, monkeypatch, None)
    families = ("recon.faulted", "testgen.mutant")
    expected = [(f"{f}:dev:000", smoke.listed_sha(f, 0)) for f in families]
    assert [(r["item_id"], r["sha256"]) for r in body["records"]] == expected
    assert body["k10_pass"] is True


def test_th10_a_fault_after_a_scorable_record_still_fails_k10(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = smoke_main(tmp_path, monkeypatch, 1)
    assert len(body["records"]) == 1
    assert (body["adjudicator_fault"], body["k10_pass"]) == (True, False)
