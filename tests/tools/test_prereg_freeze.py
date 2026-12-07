"""Pre-registered tests for tools/prereg_freeze.py (plan §2.4, §2.6, W1-14). IDs F-01..F-12.

F-01..F-05 were pre-registered in 015d721 (branch eng/W1-14-prereg) before the tool existed, and
moved here verbatim when PR-06 was split; the repository helpers are in prereg_repo.py. F-06 was
added after the first CI run (src coverage 87% < 90%) and is not pre-registered. F-07..F-12 test
ADR-0039 step 1 (the tagless clone, provenance mode and the `history` mark in tests/conftest.py)
and are not pre-registered; F-12 answers Fable's PR 288 minors m-2 and m-4 (m-3 is in F-10c).
"""

import hashlib
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from prereg_repo import (
    AMENDMENT,
    SCOPE,
    commit,
    export,
    freeze,
    git,
    keypair,
    make_repo,
    tag,
    write,
)

import conftest
from bindline.prereg import manifest
from tools import prereg_freeze as pf

REPO = Path(pf.__file__).resolve().parents[1]

Run = Callable[..., tuple[int, str, str]]


@pytest.fixture
def run(capsys: pytest.CaptureFixture[str]) -> Run:
    def _run(*args: str) -> tuple[int, str, str]:
        code = pf.main(list(args))
        out, err = capsys.readouterr()
        return code, out, err

    return _run


# F-01..F-05: tools/prereg_freeze.py


def test_f01_state_a_passes_on_an_unfrozen_repo(run: Run, tmp_path: Path) -> None:
    code, out, err = run("verify", "--root", str(make_repo(tmp_path)))
    assert (code, err) == (0, "")
    assert "state (a)" in out


def test_f01b_the_repository_itself_verifies(run: Run) -> None:
    assert run("verify", "--root", str(REPO))[0] == 0


def test_f02_manifest_lists_the_scope_sorted_with_lf_hashes(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    (repo / "prereg/T3-test-3.md").write_bytes(b"# T3\r\nline\r\n")
    assert run("manifest", "--root", str(repo))[0] == 0
    lines = (repo / "prereg/MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
    assert [line.split("  ", 1)[1] for line in lines] == sorted(SCOPE)
    t3 = next(line for line in lines if line.endswith("T3-test-3.md"))
    assert t3.split("  ")[0] == hashlib.sha256(b"# T3\nline\n").hexdigest()


@pytest.mark.parametrize(
    "change",
    ["missing-T5", "second-T1", "missing-adr", "manifest-exists"],
)
def test_f02b_manifest_fails_closed(run: Run, tmp_path: Path, change: str) -> None:
    repo = make_repo(tmp_path)
    if change == "missing-T5":
        (repo / "prereg/T5-test-5.md").unlink()
    elif change == "second-T1":
        write(repo, {"prereg/T1-other.md": "# T1 again\n"})
    elif change == "missing-adr":
        (repo / "docs/adr/0009-version-unknown.md").unlink()
    else:
        write(repo, {"prereg/MANIFEST.sha256": "\n"})
    assert run("manifest", "--root", str(repo))[0] == 2


def test_f03_state_b_passes_and_tolerates_crlf_checkouts(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    freeze(repo)
    code, out, err = run("verify", "--root", str(repo))
    assert (code, err) == (0, "")
    assert "state (b)" in out
    (repo / "prereg/T2-test-2.md").write_bytes(b"# T2\r\n")
    assert run("verify", "--root", str(repo))[0] == 0


@pytest.mark.parametrize("change", ["edit-listed", "drop-line", "list-missing", "malformed"])
def test_f03b_state_b_fails_on_a_changed_tree_or_manifest(
    run: Run, tmp_path: Path, change: str
) -> None:
    repo = make_repo(tmp_path)
    freeze(repo)
    manifest = repo / "prereg/MANIFEST.sha256"
    lines = manifest.read_text(encoding="utf-8").splitlines(keepends=True)
    if change == "edit-listed":
        write(repo, {"prereg/T2-test-2.md": "# T2 edited\n"})
    elif change == "drop-line":
        manifest.write_text("".join(lines[1:]), encoding="utf-8")
    elif change == "list-missing":
        manifest.write_text("".join(lines) + f"{'0' * 64}  prereg/T9-x.md\n", encoding="utf-8")
    else:
        manifest.write_text("".join(lines) + "not a manifest line\n", encoding="utf-8")
    code, _, err = run("verify", "--root", str(repo))
    assert code == 1
    assert "prereg: FAIL" in err


def test_f04_signed_state_c_passes(run: Run, tmp_path: Path) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key)
    code, out, err = run("verify", "--root", str(repo))
    assert (code, err) == (0, "")
    assert "state (c)" in out


def test_f04b_unsigned_tag_fails_state_c(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, signer=keypair(tmp_path, "operator"))
    freeze(repo)
    tag(repo, "prereg-v1", None)
    code, _, err = run("verify", "--root", str(repo))
    assert code == 1
    assert "prereg-v1" in err


@pytest.mark.parametrize(
    "change", ["edit-after-tag", "regenerated-manifest", "manifest-deleted", "other-key"]
)
def test_f04c_signed_state_c_fails(run: Run, tmp_path: Path, change: str) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", keypair(tmp_path, "intruder") if change == "other-key" else key)
    if change in {"edit-after-tag", "regenerated-manifest"}:
        write(repo, {"prereg/T1-test-1.md": "# T1 changed after the freeze\n"})
        if change == "regenerated-manifest":
            (repo / "prereg/MANIFEST.sha256").unlink()
            assert run("manifest", "--root", str(repo))[0] == 0
        commit(repo, "edit")
    elif change == "manifest-deleted":
        (repo / "prereg/MANIFEST.sha256").unlink()
        commit(repo, "drop manifest")
    assert run("verify", "--root", str(repo))[0] == 1


def test_f04d_signed_amendment_with_its_own_tag_passes(run: Run, tmp_path: Path) -> None:
    key = keypair(tmp_path, "operator")
    repo = make_repo(tmp_path, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key, when=1)
    write(repo, {AMENDMENT: "Tests affected: T2\n"})
    assert run("amend", AMENDMENT, "--root", str(repo))[0] == 0
    commit(repo, "amendment")
    assert run("verify", "--root", str(repo))[0] == 0
    tag(repo, "prereg-v1-a1", key, when=2)
    assert run("verify", "--root", str(repo))[0] == 0


def test_f05_amend_appends_one_line_and_keeps_the_base(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    freeze(repo)
    before = (repo / "prereg/MANIFEST.sha256").read_bytes()
    write(repo, {AMENDMENT: "Tests affected: T1\n"})
    assert run("amend", AMENDMENT, "--root", str(repo))[0] == 0
    after = (repo / "prereg/MANIFEST.sha256").read_bytes()
    assert after.startswith(before)
    added = after[len(before) :].decode()
    assert added == f"{hashlib.sha256(b'Tests affected: T1\n').hexdigest()}  {AMENDMENT}\n"


@pytest.mark.parametrize(
    "target", ["outside", "missing", "already-listed", "bad-name", "no-manifest"]
)
def test_f05b_amend_fails_closed(run: Run, tmp_path: Path, target: str) -> None:
    repo = make_repo(tmp_path)
    if target != "no-manifest":
        freeze(repo)
    path = {
        "outside": "prereg/T1-test-1.md",
        "missing": "prereg/amendments/A-0002-absent.md",
        "already-listed": AMENDMENT,
        "bad-name": "prereg/amendments/fix.md",
        "no-manifest": AMENDMENT,
    }[target]
    write(repo, {AMENDMENT: "Tests affected: T1\n", "prereg/amendments/fix.md": "x\n"})
    if target == "already-listed":
        assert run("amend", AMENDMENT, "--root", str(repo))[0] == 0
    assert run("amend", path, "--root", str(repo))[0] == 2


# F-06 (added after the first CI run, not pre-registered): the shared helpers fail closed.


def test_f06_helpers_fail_closed(run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = make_repo(tmp_path)
    assert manifest.manifest_at(repo, "HEAD") is None
    assert manifest.tag_verifies(repo, "HEAD") is False  # no .github/allowed_signers
    (repo / "prereg/MANIFEST.sha256").write_bytes(b"\xff\n")
    commit(repo, "a manifest that is not UTF-8")
    with pytest.raises(manifest.PreregError):
        manifest.manifest_at(repo, "HEAD")
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    assert run("verify", "--root", str(plain))[0] == 2
    monkeypatch.setattr("shutil.which", lambda _name: None)
    with pytest.raises(manifest.PreregError, match="git not found"):
        manifest.git(repo, "status")


def test_f06b_prereg_tags_keeps_only_prereg_tags_newest_first(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    git(repo, "tag", "v1")
    git(repo, "tag", "prereg-light")
    tag(repo, "prereg-v1", None, when=1)
    tag(repo, "prereg-v2", None, when=2)
    assert manifest.prereg_tags(repo) == ["prereg-v2", "prereg-v1", "prereg-light"]


# F-07..F-10 (ADR-0039 step 1, not pre-registered): a tagless clone fails; provenance mode.


@pytest.fixture
def tagged(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    """A frozen repository with prereg-v1, one amendment and prereg-v1-a1 (unsigned tags)."""
    repo = make_repo(tmp_path)
    freeze(repo)
    tag(repo, "prereg-v1", None, when=1)
    write(repo, {AMENDMENT: "Tests affected: T2\n"})
    assert pf.main(["amend", AMENDMENT, "--root", str(repo)]) == 0
    commit(repo, "amendment")
    tag(repo, "prereg-v1-a1", None, when=2)
    capsys.readouterr()  # the setup's own output
    return repo


def test_f07_a_tagless_clone_whose_manifest_lists_an_amendment_fails(
    run: Run, tagged: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tagged
    monkeypatch.setattr(pf, "tag_verifies", lambda _root, _tag: True)  # unsigned throwaway tags
    assert run("verify", "--root", str(repo))[0] == 0
    git(repo, "tag", "-d", "prereg-v1", "prereg-v1-a1")
    code, out, err = run("verify", "--root", str(repo))
    assert (code, out) == (1, "")
    assert "lists 1 amendments but no prereg-* tag is present" in err


def test_f08_provenance_mode_passes_on_an_export_and_says_what_it_cannot_check(
    run: Run, tagged: Path, tmp_path: Path
) -> None:
    public = export(tagged, tmp_path / "public")
    assert manifest.prereg_tags(public) == []
    code, out, err = run("verify", "--root", str(public))
    assert (code, err) == (0, "")
    assert "prereg: provenance mode: prereg/MANIFEST.sha256 matches (11 files)" in out
    assert "2 recorded tags match its leading lines" in out
    assert pf.PRIVATE_ONLY in out


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("edit-file", "prereg/T2-test-2.md: does not match its line"),
        ("prefix-digest", "prereg-v1: the first 10 lines"),
        ("line-count", "prereg-v1-a1: prereg/MANIFEST.sha256 has fewer than 12 lines"),
        ("rewritten-amendment", "prereg-v1-a1: the first 11 lines"),
        ("no-block", "expected one '## Pre-registration tags' heading, found 0"),
    ],
)
def test_f08b_provenance_mode_fails_on_an_altered_file_or_record(
    run: Run, tagged: Path, tmp_path: Path, change: str, message: str
) -> None:
    public = export(tagged, tmp_path / "public")
    marker = public / pf.PROVENANCE
    text = marker.read_text(encoding="utf-8")
    first, last = pf.parse_tag_section(text)
    if change == "edit-file":
        write(public, {"prereg/T2-test-2.md": "# T2 edited in the export\n"})
    elif change == "prefix-digest":
        digest = first.manifest_prefix_sha256
        marker.write_text(text.replace(digest, digest[:-1] + "01"[digest[-1] == "0"]))
    elif change == "line-count":
        marker.write_text(text.replace("manifest_lines=11", "manifest_lines=12"))
    elif change == "rewritten-amendment":  # the file and its manifest line agree; the tag does not
        new = "Tests affected: T1, T2\n"
        lines = (public / "prereg/MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
        lines[-1] = f"{hashlib.sha256(new.encode()).hexdigest()}  {AMENDMENT}"
        write(public, {AMENDMENT: new, "prereg/MANIFEST.sha256": "\n".join(lines) + "\n"})
    else:
        marker.write_text(text.replace("## Pre-registration tags", "## Tags"))
    assert last.manifest_lines == 11
    code, out, err = run("verify", "--root", str(public))
    assert (code, out) == (1, "")
    assert message in err


def test_f08c_provenance_mode_fails_when_no_recorded_tag_covers_the_last_manifest_line(
    run: Run, tagged: Path, tmp_path: Path
) -> None:
    second = "prereg/amendments/A-0002-later.md"
    write(tagged, {second: "Tests affected: T3\n"})
    assert run("amend", second, "--root", str(tagged))[0] == 0
    commit(tagged, "amendment, exported before its tag")
    public = export(tagged, tmp_path / "public")
    assert pf.parse_tag_section((public / pf.PROVENANCE).read_text())[-1].manifest_lines == 11
    code, out, err = run("verify", "--root", str(public))
    assert (code, out) == (1, "")
    assert "prereg: FAIL prereg/MANIFEST.sha256 has 12 lines but the last recorded tag," in err
    assert "prereg-v1-a1, covers 11: the export carries a manifest line that no recorded tag" in err
    assert err.count("prereg: FAIL") == 1


@pytest.mark.parametrize("where", ["marker-in-the-private-repo", "tag-in-the-export"])
def test_f09_the_marker_and_a_prereg_tag_together_fail_closed(
    run: Run, tagged: Path, tmp_path: Path, where: str
) -> None:
    repo = tagged
    if where == "marker-in-the-private-repo":
        write(repo, {pf.PROVENANCE: pf.render_tag_section(repo)})
    else:
        repo = export(repo, tmp_path / "public")
        tag(repo, "prereg-v1", None)
    code, out, err = run("verify", "--root", str(repo))
    assert (code, out) == (2, "")
    assert "prereg: fail closed: PROVENANCE.md marks a public export" in err


def test_f10_the_tag_block_records_each_tag_oldest_first_and_parses_back(tagged: Path) -> None:
    repo = tagged
    records = pf.tag_records(repo)
    assert [(r.tag, r.manifest_lines) for r in records] == [("prereg-v1", 10), ("prereg-v1-a1", 11)]
    for record in records:
        assert record.object == git(repo, "rev-parse", f"refs/tags/{record.tag}").strip()
        assert record.commit == git(repo, "rev-parse", f"{record.tag}^{{commit}}").strip()
        listed = git(repo, "show", f"{record.tag}:prereg/MANIFEST.sha256").encode()
        assert record.manifest_prefix_sha256 == hashlib.sha256(listed).hexdigest()
    section = pf.render_tag_section(repo)
    assert section.startswith("## Pre-registration tags\n")
    assert f"```text\n{records[0].line()}\n{records[1].line()}\n```\n" in section
    assert pf.parse_tag_section(f"# Provenance\n\n{section}\n## Next\n") == records


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("lightweight-tag", "prereg-light: not an annotated tag"),
        ("manifest-not-a-prefix", "prereg-v1: its prereg/MANIFEST.sha256 is not the leading lines"),
        ("short-manifest", "prereg-v1-a1: its prereg/MANIFEST.sha256 is not the leading lines"),
    ],
)
def test_f10b_rendering_the_block_fails_closed(tagged: Path, problem: str, message: str) -> None:
    target = tagged / "prereg/MANIFEST.sha256"
    lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
    if problem == "lightweight-tag":
        git(tagged, "tag", "prereg-light")
    elif problem == "manifest-not-a-prefix":
        target.write_text("".join([lines[1], lines[0], *lines[2:]]), encoding="utf-8")
    else:
        target.write_text("".join(lines[:-1]), encoding="utf-8")
    with pytest.raises(manifest.PreregError, match=message):
        pf.render_tag_section(tagged)


@pytest.mark.parametrize(
    ("block", "message"),
    [
        ("```text\n{line}\n{line}\n```", "repeats a tag"),
        ("```text\n{line} extra\n```", "malformed"),
        ("```text\n{zero}\n```", "malformed"),
        ("```text\n```", "records no prereg-\\* tag"),
        ("```\n{line}\n```", "not a closed ```text fence"),
        ("```text\n{line}\n", "not a closed ```text fence"),
        ("## Later\n```text\n{line}\n```", "not a closed ```text fence"),
    ],
    ids=[
        "repeated", "malformed", "zero-lines", "empty", "untyped-fence", "unclosed",
        "heading-first",
    ],
)  # fmt: skip
def test_f10c_parsing_the_block_fails_closed(tagged: Path, block: str, message: str) -> None:
    line = pf.tag_records(tagged)[0].line()
    zero = line.replace("manifest_lines=10 ", "manifest_lines=0 ")
    assert zero != line
    text = "## Pre-registration tags\n\n" + block.format(line=line, zero=zero) + "\n"
    with pytest.raises(manifest.PreregError, match=message):
        pf.parse_tag_section(text)


def test_f12_a_marker_with_no_manifest_fails(run: Run, tagged: Path, tmp_path: Path) -> None:
    public = export(tagged, tmp_path / "public")
    (public / "prereg/MANIFEST.sha256").unlink()
    code, out, err = run("verify", "--root", str(public))
    assert (code, out) == (1, "")
    assert "prereg: FAIL prereg/MANIFEST.sha256 is missing but PROVENANCE.md is present" in err


def test_f12b_recorded_line_counts_must_not_decrease(
    run: Run, tagged: Path, tmp_path: Path
) -> None:
    public = export(tagged, tmp_path / "public")
    marker = public / pf.PROVENANCE
    first, last = pf.parse_tag_section(marker.read_text(encoding="utf-8"))
    text = marker.read_text(encoding="utf-8").replace(first.line(), "FIRST")
    marker.write_text(text.replace(last.line(), first.line()).replace("FIRST", last.line()))
    code, out, err = run("verify", "--root", str(public))
    assert (code, out) == (1, "")
    assert "prereg-v1: records 10 manifest lines, fewer than prereg-v1-a1 before it (11)" in err
    assert err.count("prereg: FAIL") == 2  # and the last record no longer covers line 11


def test_f12c_tags_prints_the_block_and_provenance_problems_needs_no_git(
    run: Run, tagged: Path, tmp_path: Path
) -> None:
    code, out, err = run("tags", "--root", str(tagged))
    assert (code, out, err) == (0, pf.render_tag_section(tagged), "")
    plain = tmp_path / "plain"  # an export tree before its git init: no repository at all
    plain.mkdir()
    assert pf.provenance_problems(plain) == ["prereg/MANIFEST.sha256 or PROVENANCE.md is missing"]
    public = export(tagged, tmp_path / "public")
    assert pf.provenance_problems(public) == []
    write(public, {"prereg/T2-test-2.md": "# T2 edited\n"})
    assert pf.provenance_problems(public) == ["prereg/T2-test-2.md: does not match its line"]
    write(public, {"prereg/MANIFEST.sha256": "not a manifest line\n"})
    assert pf.provenance_problems(public) == [
        "prereg/MANIFEST.sha256 line 1 is malformed or repeats a path"
    ]


class Item:
    """The two methods of pytest.Item that the `history` hook calls."""

    def __init__(self, *, marked: bool) -> None:
        self.marked = marked
        self.added: list[pytest.MarkDecorator] = []

    def get_closest_marker(self, name: str) -> object | None:
        return name if self.marked and name == "history" else None

    def add_marker(self, marker: pytest.MarkDecorator) -> None:
        self.added.append(marker)


def test_f11_the_history_mark_skips_only_in_an_export_with_one_reason(tmp_path: Path) -> None:
    assert conftest.EXPORT_MARKER == pf.PROVENANCE
    items = [Item(marked=True), Item(marked=False)]
    config = cast(pytest.Config, SimpleNamespace(rootpath=tmp_path))
    conftest.pytest_collection_modifyitems(config, cast(list[pytest.Item], items))
    assert [item.added for item in items] == [[], []]
    write(tmp_path, {pf.PROVENANCE: "# Provenance\n"})
    conftest.pytest_collection_modifyitems(config, cast(list[pytest.Item], items))
    assert [len(item.added) for item in items] == [1, 0]
    mark = items[0].added[0].mark
    assert (mark.name, mark.kwargs) == ("skip", {"reason": conftest.HISTORY_REASON})
