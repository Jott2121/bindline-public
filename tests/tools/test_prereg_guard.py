"""Pre-registered tests for bindline.prereg.guard.require_frozen (plan §2.5, W1-14). IDs G-01..G-07.

Pre-registered in 015d721 (branch eng/W1-14-prereg) before the guard existed, and moved here
verbatim when PR-06 was split; the repository helpers are in prereg_repo.py.
"""

import shutil
from pathlib import Path

import pytest
from prereg_repo import AMENDMENT, commit, export, freeze, keypair, make_repo, tag, write

from bindline.prereg import guard
from tools import prereg_freeze as pf


@pytest.fixture(autouse=True)
def lock_check_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """The throwaway repositories have no uv.lock; `uv lock --check` is stubbed to pass.

    Added with PR-06c (not pre-registered). G-10 replaces the stub to test the check itself.
    """
    monkeypatch.setattr(guard, "_lock_problem", lambda _root: "")


def refused(capsys: pytest.CaptureFixture[str], repo: Path, test_id: str) -> str:
    with pytest.raises(SystemExit) as exc:
        guard.require_frozen(test_id, root=repo)
    assert exc.value.code == guard.REFUSED_EXIT == 3
    err = capsys.readouterr().err
    assert err.startswith("REFUSED: protocol ")
    return err


# G-01..G-07: bindline.prereg.guard.require_frozen


def test_g01_signed_clean_protocol_passes(tmp_path: Path) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key)
    assert guard.require_frozen("T1", root=repo) == "prereg-v1"


def test_g02_signed_committed_edit_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key)
    write(repo, {"prereg/T1-test-1.md": "# T1 edited\n"})
    commit(repo, "edit")
    assert "REFUSED: protocol prereg/T1-test-1.md not frozen" in refused(capsys, repo, "T1")


def test_g03_signed_uncommitted_change_in_prereg_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key)
    write(repo, {"prereg/notes.md": "scratch\n"})
    refused(capsys, repo, "T1")


def test_g04_unsigned_tag_is_refused(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    repo = make_repo(tmp_path, signer=keypair(tmp_path, "operator"))
    freeze(repo)
    tag(repo, "prereg-v1", None)
    refused(capsys, repo, "T1")


def test_g04b_signed_by_another_key_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    repo = make_repo(tmp_path, signer=keypair(tmp_path, "operator"))
    freeze(repo)
    tag(repo, "prereg-v1", keypair(tmp_path, "intruder"))
    refused(capsys, repo, "T1")


def test_g05_signed_newest_tag_listing_the_protocol_decides(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key, when=1)
    tag(repo, "prereg-v1-a1", None, when=2)
    refused(capsys, repo, "T1")


def test_g05b_signed_amendment_tag_is_the_newest_that_lists_t1(tmp_path: Path) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key, when=1)
    write(repo, {AMENDMENT: "Tests affected: T2\n"})
    assert pf.main(["amend", AMENDMENT, "--root", str(repo)]) == 0
    commit(repo, "amendment")
    tag(repo, "prereg-v1-a1", key, when=2)
    assert guard.require_frozen("T1", root=repo) == "prereg-v1-a1"


@pytest.mark.parametrize("test_id", ["T1", "T9", "T1; true"])
def test_g06_no_tag_or_unknown_test_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, test_id: str
) -> None:
    repo = make_repo(tmp_path)
    freeze(repo)
    refused(capsys, repo, test_id)


@pytest.mark.parametrize(
    ("text", "test_id", "outcome"),
    [
        ("Tests affected: T1, T3\n", "T1", "refused"),
        ("Tests affected: T2\n", "T1", "passes"),
        ("no tests line\n", "T1", "refused"),
    ],
    ids=["touches-T1", "touches-T2-only", "unparsable"],
)
def test_g07_signed_untagged_amendment_touching_the_test_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, text: str, test_id: str, outcome: str
) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key)
    write(repo, {AMENDMENT: text})
    assert pf.main(["amend", AMENDMENT, "--root", str(repo)]) == 0
    commit(repo, "amendment, not yet tagged")
    if outcome == "passes":
        assert guard.require_frozen(test_id, root=repo) == "prereg-v1"
    else:
        refused(capsys, repo, test_id)


# G-08..G-12: the full check (PR-06c, F-a09). Pre-registered before the code. Except G-12, they
# stub the tag signature so that they run without ssh signing; G-12 signs for real (CI only).


def frozen_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A frozen repository with an unsigned prereg-v1 tag that the stub treats as verified."""
    monkeypatch.setattr(guard, "tag_verifies", lambda _root, _tag: True)
    repo = make_repo(tmp_path)
    write(repo, {"src.py": "x = 1\n"})
    commit(repo, "a file outside prereg/")
    freeze(repo)
    tag(repo, "prereg-v1", None)
    return repo


def test_g08_committed_edit_to_another_frozen_file_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = frozen_repo(tmp_path, monkeypatch)
    assert guard.require_frozen("T1", root=repo) == "prereg-v1"
    write(repo, {"prereg/COMMON.md": "# COMMON, a 90% interval now\n"})
    commit(repo, "edit COMMON only")
    assert "prereg/COMMON.md" in refused(capsys, repo, "T1")


@pytest.mark.parametrize("change", ["untracked", "modified"])
def test_g09_any_uncommitted_change_in_the_tree_is_refused(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    repo = frozen_repo(tmp_path, monkeypatch)
    name = "scratch.txt" if change == "untracked" else "src.py"
    write(repo, {name: "x = 2\n"})
    assert "working tree" in refused(capsys, repo, "T1")


def test_g10_a_failing_or_missing_lock_check_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = frozen_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(guard, "_lock_problem", lambda _root: "uv lock --check failed")
    assert "uv lock --check failed" in refused(capsys, repo, "T1")
    monkeypatch.undo()
    real_which = shutil.which
    monkeypatch.setattr("shutil.which", lambda name: None if name == "uv" else real_which(name))
    assert "uv" in guard._lock_problem(repo)


def test_g11_a_fully_clean_repository_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = frozen_repo(tmp_path, monkeypatch)
    seen: list[Path] = []

    def record(root: Path) -> str:
        seen.append(root)
        return ""

    monkeypatch.setattr(guard, "_lock_problem", record)
    assert guard.require_frozen("T1", root=repo) == "prereg-v1"
    assert seen == [repo]


def test_g12_signed_committed_edit_to_the_vocabulary_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key)
    assert guard.require_frozen("T1", root=repo) == "prereg-v1"
    write(repo, {"vocab/task_class.yaml": "classes: [new.class]\n"})
    commit(repo, "edit the frozen vocabulary")
    assert "vocab/task_class.yaml" in refused(capsys, repo, "T1")


def test_g13_the_real_lock_check_passes_on_this_repository() -> None:
    """Added after the code (not pre-registered): the one branch the stubs cannot reach."""
    repo = Path(guard.__file__).resolve().parents[3]
    assert (repo / "uv.lock").is_file()
    assert guard._lock_problem(repo) == ""


def test_g14_an_export_with_provenance_md_and_no_tag_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Added with ADR-0039 step 1 (not pre-registered): the guard has no provenance mode."""
    repo = frozen_repo(tmp_path, monkeypatch)
    assert guard.require_frozen("T1", root=repo) == "prereg-v1"
    public = export(repo, tmp_path / "public")
    assert pf.main(["verify", "--root", str(public)]) == 0  # provenance mode passes the export
    assert "provenance mode" in capsys.readouterr().out
    assert "no prereg-* tag lists it" in refused(capsys, public, "T1")
