"""Tests for tools/t2/smoke.py, IDs K-01..K-10 (T2 line 114, K10; T2G-F7 R7; T2G-F8).

A fake `chat` stands in for the models; no model runs here. The items are the committed
development set (line 38), which the smoke test exists to use.
"""

import contextlib
import hashlib
import json
from pathlib import Path

import pytest
from tools.t2 import adjudicate, local, render, sandbox, smoke


def answer(text: str) -> local.Call:
    return local.Call("answer", text, 10, 2, 0.1, 1)


def chat_returning(call: local.Call) -> smoke.Chat:
    return lambda _system, _user: call


RECON = smoke.dev_item("recon.faulted", 0)
TESTGEN = smoke.dev_item("testgen.mutant", 0)


def test_k01_recon_answers_are_scored_and_only_scorable_ones_pass_k10() -> None:
    reference = json.loads(RECON)["reference"]
    kind, rid = reference.split(" ")
    cases = {
        f"FAULT: {kind} {rid}": ("correct", True),
        f"FAULT: {kind} R0000": ("wrong", True),
        "no idea": ("unparseable", False),
        "": ("unparseable", False),
    }
    for text, (outcome, scorable) in cases.items():
        record = smoke.run_item("recon.faulted", RECON, chat_returning(answer(text)))
        assert (record["outcome"], record["scorable"]) == (outcome, scorable)
        assert record["answer"] == text
    timed_out = smoke.run_item(
        "recon.faulted", RECON, chat_returning(local.Call("timeout", "", None, None, 600.0, 1))
    )
    assert (timed_out["outcome"], timed_out["scorable"]) == ("timeout", False)
    fault = smoke.run_item(
        "recon.faulted", RECON, chat_returning(local.Call("fault", "", None, None, 1.0, 3))
    )
    assert (fault["outcome"], fault["scorable"]) == ("fault", False)


@pytest.mark.skipif(not sandbox.available(), reason="the sandbox cannot start here")
def test_k02_testgen_answers_run_in_the_sandbox() -> None:
    obj = json.loads(TESTGEN)
    good = f"```python\n{obj['reference_tests']}```\n"
    record = smoke.run_item("testgen.mutant", TESTGEN, chat_returning(answer(good)))
    assert (record["outcome"], record["scorable"]) == ("correct", True)
    weak = f"```python\nfrom subject import {obj['name']}\n\n\ndef test_ok():\n    assert True\n```"
    record = smoke.run_item("testgen.mutant", TESTGEN, chat_returning(answer(weak)))
    assert (record["outcome"], record["scorable"]) == ("wrong", True)


def test_k03_k10_passes_only_if_every_record_is_scorable() -> None:
    ok = {"scorable": True}
    bad = {"scorable": False}
    assert smoke.k10([ok, ok]) is True
    assert smoke.k10([ok, bad]) is False
    assert smoke.k10([]) is False


def test_k04_a_model_file_must_match_its_pin(tmp_path: Path) -> None:
    model = tmp_path / "m.gguf"
    model.write_bytes(b"weights")
    pin = {"file": "m.gguf", "sha256": hashlib.sha256(b"weights").hexdigest()}
    assert smoke.check_model(tmp_path, pin) == model
    with pytest.raises(smoke.PinMismatchError):
        smoke.check_model(tmp_path, {**pin, "sha256": "0" * 64})


def test_k05_the_receipt_names_every_hash_in_play() -> None:
    hashes = smoke.hashes()
    for key in ("system.txt", "render.py", "adjudicate.py", "runner.py", "sandbox.py", "local.py",
                "smoke.py"):  # fmt: skip
        assert len(hashes[key]) == 64
    assert hashes["local-models.json"] == hashlib.sha256(local.PINS.read_bytes()).hexdigest()
    assert len(hashes["generator"]) == 64


def test_k06_the_items_are_the_committed_development_set() -> None:
    assert hashlib.sha256(RECON).hexdigest() == smoke.listed_sha("recon.faulted", 0)
    assert hashlib.sha256(TESTGEN).hexdigest() == smoke.listed_sha("testgen.mutant", 0)
    with pytest.raises(IndexError):
        smoke.dev_item("recon.faulted", 10)


def test_k07_the_prompt_states_every_rule_of_the_source_reading_ban() -> None:
    """Fable B-1 on #59: the prompt and the adjudicator agree before any development call."""
    lines = render.system().splitlines()

    def listed(prefix: str) -> set[str]:
        (line,) = [x for x in lines if x.startswith(prefix)]
        return set(line[len(prefix) :].rstrip(";.").replace(" or ", ", ").split(", "))

    assert listed("- an import of ") == adjudicate.SOURCE_MODULES
    assert listed("- a call of ") == adjudicate.SOURCE_CALLS
    assert listed("- the names ") == adjudicate.SOURCE_NAMES
    assert listed("- the attributes or strings ") == adjudicate.SOURCE_ATTRS


def test_k08_a_mid_run_sandbox_fault_writes_a_receipt_and_exits_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fable m2 on #62: line 114's 'the adjudicator cannot run' is exit 3, receipt written."""

    def fault(*_args: object) -> dict[str, object]:
        raise sandbox.HarnessFaultError("bwrap died")

    monkeypatch.setattr(sandbox, "available", lambda: True)
    monkeypatch.setattr(local, "pins", lambda: {"models": [{"id": "m"}]})
    monkeypatch.setattr(smoke, "check_model", lambda _dir, _pin: tmp_path)
    monkeypatch.setattr(local, "serve", lambda *_a: contextlib.nullcontext("http://x"))
    monkeypatch.setattr(smoke, "run_item", fault)
    monkeypatch.setattr(smoke, "ROOT", tmp_path)
    code = smoke.main(["--models", str(tmp_path), "--server", str(tmp_path)])
    (receipt,) = (tmp_path / "data-manifests" / "t2" / "smoke").glob("*.json")
    body = json.loads(receipt.read_text())
    assert (code, body["adjudicator_fault"], body["k10_pass"], body["formal"]) == (
        3,
        True,
        False,
        False,
    )


def test_k09_a_server_that_never_goes_idle_keeps_the_records_so_far(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fable on #155, B-1: the timed-out item stays recorded when the next call is refused."""
    calls = iter([{"call": "timeout", "outcome": "timeout", "scorable": False}])

    def run(*_args: object) -> dict[str, object]:
        try:
            return next(calls)
        except StopIteration:
            raise local.ServerError(
                "the server stayed busy (a stuck generation, or no /slots answer)"
            ) from None

    monkeypatch.setattr(sandbox, "available", lambda: True)
    monkeypatch.setattr(local, "pins", lambda: {"models": [{"id": "m"}]})
    monkeypatch.setattr(smoke, "check_model", lambda _dir, _pin: tmp_path)
    monkeypatch.setattr(local, "serve", lambda *_a: contextlib.nullcontext("http://x"))
    monkeypatch.setattr(smoke, "run_item", run)
    monkeypatch.setattr(smoke, "ROOT", tmp_path)
    assert smoke.main(["--models", str(tmp_path), "--server", str(tmp_path)]) == 3
    (receipt,) = (tmp_path / "data-manifests" / "t2" / "smoke").glob("*.json")
    body = json.loads(receipt.read_text())
    assert (body["server_fault"], body["adjudicator_fault"], body["k10_pass"]) == (
        True,
        False,
        False,
    )
    assert (
        body["server_fault_reason"]
        == "the server stayed busy (a stuck generation, or no /slots answer)"
    )  # m-3
    assert [r["call"] for r in body["records"]] == ["timeout"]


def test_k10_a_server_that_is_not_the_pin_is_a_server_fault_with_its_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fable on #156, m-10: a `check_served` refusal reaches the receipt by its own message."""

    def refused(*_a: object) -> object:  # serve() refuses before it yields a URL
        raise local.ServerError("the server is serving a different model file")

    monkeypatch.setattr(sandbox, "available", lambda: True)
    monkeypatch.setattr(local, "pins", lambda: {"models": [{"id": "m"}]})
    monkeypatch.setattr(smoke, "check_model", lambda _dir, _pin: tmp_path)
    monkeypatch.setattr(local, "serve", refused)
    monkeypatch.setattr(smoke, "ROOT", tmp_path)
    assert smoke.main(["--models", str(tmp_path), "--server", str(tmp_path)]) == 3
    (receipt,) = (tmp_path / "data-manifests" / "t2" / "smoke").glob("*.json")
    body = json.loads(receipt.read_text())
    assert (body["server_fault"], body["records"]) == (True, [])
    assert body["server_fault_reason"] == "the server is serving a different model file"
