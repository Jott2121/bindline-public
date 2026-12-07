"""Who signed a card (`docs/gate/kit-and-audit.md`, B1): `signed_by`, V-16, G-10 and
`bindline cards sign`. IDs AS-01..AS-09. All data is synthetic; no T5 or T6 seed."""

import csv
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bindline.cards import validate
from bindline.cards.classes import Vocabulary
from bindline.cli import main

REPO = Path(__file__).resolve().parents[2]
QS = REPO / "examples" / "quickstart"
AS_OF = "2026-12-01T00:00:00Z"
SIGN = ["--signer", "iaudit-02", "--role", "IAUDIT", "--at", "2026-11-04T10:00:00Z"]


def unsigned(tmp_path: Path, name: str = "C-0003") -> Path:
    card = tmp_path / f"{name}.json"
    shutil.copy(QS / "cards" / f"{name}.json", card)
    return card


def test_as01_sign_adds_signed_by_and_nothing_else(tmp_path: Path) -> None:
    card = unsigned(tmp_path)
    before: dict[str, Any] = json.loads(card.read_text(encoding="utf-8"))
    assert main(["cards", "sign", str(card), *SIGN]) == 0
    after: dict[str, Any] = json.loads(card.read_text(encoding="utf-8"))
    assert after.pop("signed_by") == {"signer": "iaudit-02", "role": "IAUDIT",
                                      "signed_at": "2026-11-04T10:00:00Z"}  # fmt: skip
    assert after == before
    assert validate.check_text(card.read_text(encoding="utf-8")).rule == "OK"


REFUSALS = {
    "already signed": (["--at", "2026-11-04T10:00:00Z"], "C-0001", "already signed"),
    "no Z": (["--at", "2026-11-04T10:00:00+00:00"], "C-0003", "must be a UTC instant"),
    "not an instant": (["--at", "yesterday"], "C-0003", "must be a UTC instant"),
    "space for T": (["--at", "2026-11-04 10:00:00Z"], "C-0003", "must be a UTC instant"),
    "fractional": (["--at", "2026-11-04T10:00:00.000Z"], "C-0003", "must be a UTC instant"),
    "no seconds": (["--at", "2026-11-04T10:00Z"], "C-0003", "must be a UTC instant"),
    "before measured_at": (["--at", "2020-01-01T00:00:00Z"], "C-0003", "V-16"),
    "unknown role": (["--role", "AP-OPS"], "C-0003", "V-16"),
    "bad signer": (["--signer", "Jane Doe"], "C-0003", "staff ID, not a name"),
}


@pytest.mark.parametrize(("change", "name", "says"), REFUSALS.values(), ids=list(REFUSALS))
def test_as02_sign_refuses_and_leaves_the_card_as_it_was(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: list[str], name: str, says: str
) -> None:
    card = unsigned(tmp_path, name)
    before = card.read_bytes()
    args = dict(zip(SIGN[::2], SIGN[1::2], strict=True))
    args.update(dict(zip(change[::2], change[1::2], strict=True)))
    assert main(["cards", "sign", str(card), *[x for kv in args.items() for x in kv]]) == 2
    assert says in capsys.readouterr().out
    assert card.read_bytes() == before
    assert not list(tmp_path.glob(".*.tmp"))


def test_as03_a_declared_role_may_sign_and_a_broken_card_is_refused(tmp_path: Path) -> None:
    card = unsigned(tmp_path)
    declared = tmp_path / "task_classes.toml"
    declared.write_text('[work_streams]\n[owner_roles]\nAP-OPS = "payables"\n', encoding="utf-8")
    args = ["cards", "sign", str(card), "--signer", "ap-lead", "--role", "AP-OPS", "--at",
            "2026-11-04T10:00:00Z", "--task-classes", str(declared)]  # fmt: skip
    assert main(args) == 0
    broken = tmp_path / "C-0009.json"
    broken.write_text("{}", encoding="utf-8")
    assert main(["cards", "sign", str(broken), *SIGN]) == 2
    assert broken.read_text(encoding="utf-8") == "{}"


def test_as04_v16_checks_the_instant_and_the_role() -> None:
    doc: dict[str, Any] = json.loads((QS / "cards" / "C-0003.json").read_text(encoding="utf-8"))
    doc["signed_by"] = {"signer": "s1", "role": "FPA", "signed_at": "2026-11-04T10:00:00Z"}
    assert validate.check_text(json.dumps(doc)).rule == "OK"
    doc["signed_by"]["role"] = "AP-OPS"
    assert validate.check_text(json.dumps(doc)).rule == "V-16"
    vocab = Vocabulary(owners=frozenset({"AP-OPS"}))
    assert validate.check_text(json.dumps(doc), vocab).rule == "OK"
    doc["signed_by"]["signed_at"] = doc["measured_at"]  # the same instant is allowed
    assert validate.check_text(json.dumps(doc), vocab).rule == "OK"
    doc["signed_by"]["signed_at"] = "2020-01-01T00:00:00Z"
    assert validate.check_text(json.dumps(doc), vocab).rule == "V-16"
    doc["signed_by"] = {"signer": "s1", "role": "FPA"}
    assert validate.check_text(json.dumps(doc)).rule == "V-00"


def findings(tmp_path: Path, cards: Path, out: str) -> list[dict[str, str]]:
    args = ["check", str(QS / "plan.csv"), "--cards", str(cards), "--rules", str(QS / "rules"),
            "--as-of", AS_OF, "--out", str(tmp_path / out)]  # fmt: skip
    assert main(args) == 20
    with (tmp_path / out / "blocked_claims.csv").open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["rule_id"] == "R-SIG-01"]


def test_as05_g10_flags_an_unsigned_card_and_one_signed_after_as_of(tmp_path: Path) -> None:
    cards = tmp_path / "cards"
    shutil.copytree(QS / "cards", cards)
    (hit,) = findings(tmp_path, cards, "unsigned")
    assert (hit["card_id"], hit["work_stream"], hit["reason"]) == (
        "C-0003",
        "triage",
        "card is not signed",
    )
    assert "bindline cards sign" in hit["to_clear"]
    late = ["--signer", "s1", "--role", "IAUDIT", "--at", "2026-12-02T00:00:00Z"]
    assert main(["cards", "sign", str(cards / "C-0003.json"), *late]) == 0
    (hit,) = findings(tmp_path, cards, "late")
    assert hit["reason"] == "card signed 2026-12-02T00:00:00Z, after as_of"
    shutil.copy(QS / "cards" / "C-0003.json", cards / "C-0003.json")
    assert main(["cards", "sign", str(cards / "C-0003.json"), *SIGN]) == 0
    assert findings(tmp_path, cards, "signed") == []


def test_as06_a_symlinked_card_is_refused_and_its_target_left_alone(tmp_path: Path) -> None:
    target = unsigned(tmp_path)
    link = tmp_path / "link.json"
    link.symlink_to(target)
    before = target.read_bytes()
    assert main(["cards", "sign", str(link), *SIGN]) == 2
    assert link.is_symlink()
    assert target.read_bytes() == before


def test_as07_a_leftover_temporary_file_is_named_and_left_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    card = unsigned(tmp_path)
    left = tmp_path / f".{card.name}.sign.tmp"
    left.write_text("partial", encoding="utf-8")
    before = card.read_bytes()
    assert main(["cards", "sign", str(card), *SIGN]) == 2
    assert left.name in capsys.readouterr().out
    assert (card.read_bytes(), left.read_text(encoding="utf-8")) == (before, "partial")
    left.unlink()
    assert main(["cards", "sign", str(card), *SIGN]) == 0
    assert not left.exists()


def test_as08_a_failed_write_leaves_the_card_and_no_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    card = unsigned(tmp_path)
    before = card.read_bytes()

    def fail(*_args: object) -> Path:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", fail)
    assert main(["cards", "sign", str(card), *SIGN]) == 2
    assert card.read_bytes() == before
    assert not list(tmp_path.glob(".*.tmp"))


def test_as09_a_racing_file_made_by_another_run_is_never_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    card = unsigned(tmp_path)
    other = tmp_path / f".{card.name}.sign.tmp"
    real_open = Path.open

    def racing_open(self: Path, mode: str = "r", *args: object, **kwargs: object) -> object:
        if self == other and mode == "x":
            other.write_text("another run", encoding="utf-8")  # appears after the check
        return real_open(self, mode, *args, **kwargs)  # type: ignore[call-overload]

    monkeypatch.setattr(Path, "open", racing_open)
    assert main(["cards", "sign", str(card), *SIGN]) == 2
    assert other.read_text(encoding="utf-8") == "another run"
