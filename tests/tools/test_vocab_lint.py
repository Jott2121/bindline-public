"""Pre-registered tests for tools/vocab_lint.py (plan §1.11, §3.4; ADR-0012). IDs V-01..V-11.

The banned words are read from vocab/house_banned.yaml at run time, so no test file spells them.
"""

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from tools import vocab_lint as vl

REPO = Path(vl.__file__).resolve().parents[1]
LIST = REPO / "vocab" / "house_banned.yaml"
ENTRIES = vl.load_list(LIST)
WORDS = [e.word for e in ENTRIES]
SINGLE = next(w for w in WORDS if " " not in w)
GIT = shutil.which("git") or "git"
IDS = [f"entry-{n}" for n in range(1, len(ENTRIES) + 1)]

Run = Callable[..., tuple[int, str, str]]


def git(repo: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603 - fixed git binary, test-built arguments
        [GIT, "-c", "init.defaultBranch=main", "-C", str(repo), *args],
        check=True,
        capture_output=True,
    )


def make_repo(
    tmp_path: Path,
    files: dict[str, str],
    untracked: dict[str, str] | None = None,
    list_text: str | None = None,
) -> Path:
    """A git repository whose index holds the list file and `files`; `untracked` stays out."""
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    git(root, "init", "-q")
    text = LIST.read_text(encoding="utf-8") if list_text is None else list_text
    for rel, body in {"vocab/house_banned.yaml": text, **files}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    git(root, "add", "-A")
    for rel, body in (untracked or {}).items():
        (root / rel).write_text(body, encoding="utf-8")
    return root


@pytest.fixture
def run(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Run:
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)

    def _run(*args: str) -> tuple[int, str, str]:
        code = vl.main(list(args))
        out, err = capsys.readouterr()
        return code, out, err

    return _run


def where(err: str) -> set[str]:
    return {line.split(": ")[0] for line in err.splitlines()}


def assert_no_word(text: str) -> None:
    folded = text.casefold()
    assert not any(w.casefold() in folded for w in WORDS)


def test_v01_the_repository_passes(run: Run) -> None:
    code, out, err = run()
    assert (code, err) == (0, "")
    assert out.startswith("vocab: clean")


@pytest.mark.parametrize("index", range(len(ENTRIES)), ids=IDS)
def test_v02_each_word_is_reported_in_any_case_and_plural(
    run: Run, tmp_path: Path, index: int
) -> None:
    word = WORDS[index]
    text = f"clean line\nsome {word} here\n{word.upper()} again\nend {word.title()}s.\n"
    root = make_repo(tmp_path, {"docs/note.md": text})
    code, _, err = run("--root", str(root))
    assert code == 1
    assert where(err) == {"docs/note.md:2:6", "docs/note.md:3:1", "docs/note.md:4:5"}
    assert f"#{index + 1}" in err
    assert_no_word(err)


@pytest.mark.parametrize("index", range(len(ENTRIES)), ids=IDS)
def test_v02b_replacement_is_suggested_where_there_is_one(
    run: Run, tmp_path: Path, index: int
) -> None:
    root = make_repo(tmp_path, {"a.md": f"{WORDS[index]}\n"})
    _, _, err = run("--root", str(root))
    use = ENTRIES[index].use
    assert (f'"{use}"' in err) if use else ("reword" in err)


def test_v02c_multiword_entries_match_across_a_newline_or_hyphen(run: Run, tmp_path: Path) -> None:
    pairs = [w.split(" ", 1) for w in WORDS if " " in w]
    text = "".join(f"{a}\n{b}\n{a}-{b}\n" for a, b in pairs)
    root = make_repo(tmp_path, {"a.md": text})
    code, _, err = run("--root", str(root))
    assert code == 1
    assert len(err.splitlines()) == 2 * len(pairs)


def test_v03_only_whole_words_count(run: Run, tmp_path: Path) -> None:
    text = "".join(f"{w}ql x{w} {w}_id open{w.title()} {w.upper()}QL\n" for w in WORDS)
    root = make_repo(tmp_path, {"a.md": text})
    assert run("--root", str(root))[0] == 0


def test_v04_only_the_list_file_is_exempt(run: Run, tmp_path: Path) -> None:
    assert run("--root", str(make_repo(tmp_path / "a", {})))[0] == 0
    copy = make_repo(tmp_path / "b", {"docs/copy.yaml": LIST.read_text(encoding="utf-8")})
    code, _, err = run("--root", str(copy))
    assert code == 1
    assert where(err) >= {"docs/copy.yaml:6:11"}


def test_v05_tracked_paths_are_checked(run: Run, tmp_path: Path) -> None:
    root = make_repo(tmp_path, {f"docs/{SINGLE}-notes.md": "clean\n"})
    code, _, err = run("--root", str(root))
    assert code == 1
    assert f"docs/{SINGLE}-notes.md:0:6" in where(err)


def test_v06_untracked_files_are_ignored_but_named_files_are_checked(
    run: Run, tmp_path: Path
) -> None:
    root = make_repo(tmp_path, {}, untracked={"scratch.md": f"{SINGLE}\n"})
    assert run("--root", str(root))[0] == 0
    code, _, err = run("--root", str(root), str(root / "scratch.md"))
    assert code == 1
    assert f"{root / 'scratch.md'}:1:1" in where(err)


Z_CASES = [
    ("examples/cards/C-0001.json", "2026-10-25T00:00:00Z", 0),
    ("examples/cards/C-0001.json", "2026-10-25T00:00:00+00:00", 1),
    ("registry/r.json", "2026-10-25T08:00:00+02:00", 1),
    ("registry/r.json", "2026-10-25T00:00:00", 1),
    ("registry/r.json", "2026-10-25T00:00:00.5Z", 0),
    ("examples/a.json", "2026-10-25", 0),
    ("docs/notes.md", "2026-10-25T00:00:00+00:00", 0),
]


@pytest.mark.parametrize(("rel", "stamp", "code"), Z_CASES)
def test_v07_datetimes_in_examples_and_registry_end_in_z(
    run: Run, tmp_path: Path, rel: str, stamp: str, code: int
) -> None:
    root = make_repo(tmp_path, {rel: f'{{\n  "expires_at": "{stamp}"\n}}\n'})
    got, _, err = run("--root", str(root))
    assert got == code
    assert (f"{rel}:2:18" in where(err)) == bool(code)


def send_event(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: object) -> None:
    path = tmp_path / "event.json"
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))


def test_v08_pr_title_and_body_are_checked_in_ci(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = make_repo(tmp_path, {})
    pr = {"title": f"fix {SINGLE}", "body": f"a\nb\nsee {SINGLE}"}
    send_event(tmp_path, monkeypatch, {"pull_request": pr})
    code, _, err = run("--root", str(root))
    assert code == 1
    assert where(err) == {"<PR title>:1:5", "<PR body>:3:5"}
    assert_no_word(err)


@pytest.mark.parametrize(
    "payload",
    [{"pull_request": {"title": "ok", "body": None}}, {"head_commit": {"message": "ok"}}],
    ids=["null-body", "push-event"],
)
def test_v08b_clean_or_non_pr_events_pass(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: object
) -> None:
    root = make_repo(tmp_path, {})
    send_event(tmp_path, monkeypatch, payload)
    code, out, _ = run("--root", str(root))
    assert code == 0
    assert ("PR title and body" in out) == ("pull_request" in str(payload))


def test_v08c_an_unreadable_event_fails_closed(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = make_repo(tmp_path, {})
    send_event(tmp_path, monkeypatch, "{")
    assert run("--root", str(root))[0] == 2
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(tmp_path / "absent.json"))
    assert run("--root", str(root))[0] == 2


BAD_LISTS = {
    "empty-file": "",
    "no-words": "words: []\n",
    "wrong-top": "items:\n  - word: alpha\n",
    "duplicate": "words:\n  - word: alpha\n  - word: ALPHA\n",
    "empty-word": "words:\n  - word:\n",
    "bad-chars": "words:\n  - word: al*pha\n",
    "unknown-key": "words:\n  - word: alpha\n    other: beta\n",
    "field-first": "words:\n    use: beta\n",
}


@pytest.mark.parametrize("text", BAD_LISTS.values(), ids=list(BAD_LISTS))
def test_v09_an_unusable_list_fails_closed(run: Run, tmp_path: Path, text: str) -> None:
    code, _, err = run("--root", str(make_repo(tmp_path, {}, list_text=text)))
    assert code == 2
    assert err.startswith("vocab: ")


def test_v09b_a_root_that_is_not_a_repository_fails_closed(run: Run, tmp_path: Path) -> None:
    (tmp_path / "vocab").mkdir()
    shutil.copy(LIST, tmp_path / "vocab" / "house_banned.yaml")
    assert run("--root", str(tmp_path))[0] == 2


def test_v10_a_custom_list_is_honoured(run: Run, tmp_path: Path) -> None:
    root = make_repo(tmp_path, {"a.md": "an alpha line\n"}, list_text="words:\n  - word: alpha\n")
    code, _, err = run("--root", str(root))
    assert code == 1
    assert where(err) == {"a.md:1:4"}


def test_v11_the_repository_list_holds_the_four_locked_entries() -> None:
    assert len(ENTRIES) == 4
    assert {e.use for e in ENTRIES if e.use} == {"demand rebound", "re-solve marginal value"}
