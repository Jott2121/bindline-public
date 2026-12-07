"""Pre-registered tests for tools/scan_blocked_terms.py (plan §1.9, step W1-09b).

Written before the scanner. Every key, term, canary and digest is synthetic and built inside
the test from public dummy terms, so no secret is needed. IDs S-01..S-31 are cited in the PR.
"""

import hashlib
import hmac
import json
import secrets
import shutil
import string
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from tools import scan_blocked_terms as sbt

TERMS = ("acme widgets", "globex")
SCANNER = Path(sbt.__file__)
GIT = shutil.which("git") or "git"
GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
GIT_ID += ["-c", "tag.gpgsign=false", "-c", "init.defaultBranch=main"]
EXPECTED_JSON = "tests/fixtures/scan/canary.expected.json"
CANARY_TXT = "tests/fixtures/scan/canary.txt"
FULLWIDTH_ACME = "".join(chr(ord(c) + 0xFEE0) for c in "ACME")  # compatibility forms

Run = Callable[..., tuple[int, str, str]]


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed git binary, test-built arguments
        [GIT, *GIT_ID, "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return done.stdout


def hmac_hex(key: bytes, text: str) -> str:
    return hmac.new(key, text.encode(), hashlib.sha256).hexdigest()


def digest_lines(
    key: bytes, terms: tuple[str, ...] = TERMS, canaries: tuple[str, ...] = ()
) -> list[str]:
    lines = {f"{hmac_hex(key, t)} term" for t in terms}
    lines |= {f"{hmac_hex(key, t.replace(' ', ''))} term" for t in terms}
    lines |= {f"{hmac_hex(key, c)} canary" for c in canaries}
    return sorted(lines)


def make_repo(root: Path, files: Mapping[str, str | bytes], message: str = "init") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q")
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, bytes):
            path.write_bytes(body)
        else:
            path.write_text(body, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", message)
    return root


def disguise(canary: str) -> str:
    """camelCase plus a hyphen, as plan §1.9 asks for canary.txt."""
    return f"{canary[:3]}{canary[3].upper()}{canary[4:8]}-{canary[8:]}"


def new_canary() -> str:
    return "".join(secrets.choice(string.ascii_lowercase) for _ in range(12))


@pytest.fixture
def key(monkeypatch: pytest.MonkeyPatch) -> bytes:
    value = secrets.token_bytes(32)
    monkeypatch.setenv(sbt.KEY_ENV, value.hex())
    for name in (sbt.PATTERNS_ENV, "GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH"):
        monkeypatch.delenv(name, raising=False)
    return value


@pytest.fixture
def digests(tmp_path: Path, key: bytes) -> Path:
    path = tmp_path / "blocked_terms.hmac"
    path.write_text("".join(f"{line}\n" for line in digest_lines(key)), encoding="utf-8")
    return path


@pytest.fixture
def run(capsys: pytest.CaptureFixture[str], digests: Path) -> Run:
    def _run(*args: str | Path, with_digests: bool = True) -> tuple[int, str, str]:
        argv = [str(a) for a in args]
        if with_digests and argv[:1] not in (["enroll"], ["setup"]):
            argv += ["--digests", str(digests)]
        code = sbt.main(argv)
        out, err = capsys.readouterr()
        return code, out, err

    return _run


def no_term_in(text: str) -> bool:
    low = text.lower()
    return not any(w in low for w in ("acme", "widgets", "globex"))


# --- key handling -------------------------------------------------------------------------


def test_s01_missing_key_with_require_key_fails_closed(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "clean\n"})
    monkeypatch.delenv(sbt.KEY_ENV)
    code, _, err = run("--repo", repo, "--require-key")
    assert code == 2
    assert "BLOCKED_TERMS_KEY" in err


def test_s02_missing_key_without_require_key_skips_with_warning(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "Globex\n"})
    monkeypatch.delenv(sbt.KEY_ENV)
    code, _, err = run("--repo", repo)
    assert code == 0
    assert "skipped" in err


@pytest.mark.parametrize("bad", ["zz", "00" * 16, "00" * 33, ""])
def test_s03_malformed_key_fails_closed(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "clean\n"})
    monkeypatch.setenv(sbt.KEY_ENV, bad)
    assert run("--repo", repo, "--require-key")[0] == 2


@pytest.mark.parametrize(
    "mutate",
    [
        lambda _: [],
        lambda lines: ["nothex term", *lines[1:]],
        lambda lines: [f"{lines[0].split()[0]} other", *lines[1:]],
        lambda lines: list(reversed(lines)),
        lambda lines: [lines[0], *lines],
        lambda lines: [f"{lines[0]} extra", *lines[1:]],
    ],
    ids=["empty", "not-hex", "bad-kind", "unsorted", "duplicate", "extra-field"],
)
def test_s04_bad_digest_file_fails_closed(
    run: Run, tmp_path: Path, digests: Path, mutate: Callable[[list[str]], list[str]]
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "clean\n"})
    lines = digests.read_text(encoding="utf-8").splitlines()
    digests.write_text("".join(f"{line}\n" for line in mutate(lines)), encoding="utf-8")
    code, _, err = run("--repo", repo, "--require-key")
    assert code == 2
    assert "digest" in err


def test_s04b_missing_digest_file_fails_closed(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "clean\n"})
    code = run("--repo", repo, "--require-key", "--digests", tmp_path / "nope", with_digests=False)
    assert code[0] == 2


# --- matching -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Acme-Widgets",
        "AcmeWidgets",
        "acme_widgets",
        "ACME WIDGETS",
        "acmewidgets",
        "ACMEWidgets",
        "acme\nwidgets",
        FULLWIDTH_ACME + " widgets",
        "Acm" + chr(0xE9) + " W" + chr(0xEF) + "dgets",  # diacritics
        "x = acme.widgets()",
        "GlobexCorp",
        "globex2024",
    ],
)
def test_s05_spellings_of_a_term_are_hits(run: Run, tmp_path: Path, text: str) -> None:
    repo = make_repo(tmp_path / "r", {"notes.md": f"intro {text} outro\n"})
    assert run("--repo", repo, "--require-key")[0] == 1


@pytest.mark.parametrize("text", ["acmewidgetsx", "xacmewidgets", "acme", "widgets", "globexy"])
def test_s05b_whole_token_matching_only(run: Run, tmp_path: Path, text: str) -> None:
    repo = make_repo(tmp_path / "r", {"notes.md": f"intro {text} outro\n"})
    assert run("--repo", repo, "--require-key")[0] == 0


def test_s06_hit_format_and_no_matched_text(run: Run, tmp_path: Path, key: bytes) -> None:
    repo = make_repo(tmp_path / "r", {"notes.md": "line one\nsee AcmeWidgets here\n"})
    code, out, err = run("--repo", repo, "--require-key")
    lines = digest_lines(key)
    entry = 1 + min(
        lines.index(f"{hmac_hex(key, t)} term") for t in ("acme widgets", "acmewidgets")
    )
    assert code == 1
    assert f"notes.md:2:5: BLOCKED (entry #{entry})\n" in out
    assert out.count(": BLOCKED (") == 1
    assert no_term_in(out + err)


def test_s07_paths_are_scanned_and_never_printed(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "x\n", "reports/Acme-Widgets.csv": "ok\n"})
    code, out, err = run("--repo", repo, "--require-key")
    assert code == 1
    assert "<path #2>" in out
    assert no_term_in(out + err)


def test_s08_binary_files_scan_printable_runs(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"blob.bin": b"\x00\x01\x02GlobexCorp\x00\xff"})
    assert run("--repo", repo, "--require-key")[0] == 1
    clean = make_repo(tmp_path / "c", {"blob.bin": b"\x00Gl\x00obex\xff"})
    assert run("--repo", clean, "--require-key")[0] == 0


def test_s09_symlinks_are_not_followed(run: Run, tmp_path: Path) -> None:
    (tmp_path / "outside.txt").write_text("globex\n", encoding="utf-8")
    repo = make_repo(tmp_path / "r", {})
    (repo / "link.txt").symlink_to(tmp_path / "outside.txt")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "link")
    assert run("--repo", repo, "--require-key")[0] == 0
    (repo / "named").symlink_to("Globex.txt")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "link2")
    assert run("--repo", repo, "--require-key")[0] == 1


def test_s10_file_of_5_mb_or_more_fails_closed(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"big.txt": "a\n" * (5 * 1024 * 1024 // 2)})
    code, _, err = run("--repo", repo, "--require-key")
    assert code == 2
    assert "5 MB" in err


def test_s11_missing_tracked_file_fails_closed(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "x\n"})
    (repo / "a.txt").unlink()
    assert run("--repo", repo, "--require-key")[0] == 2


def test_s12_not_a_git_repo_fails_closed(run: Run, tmp_path: Path) -> None:
    (tmp_path / "plain").mkdir()
    assert run("--repo", tmp_path / "plain", "--require-key")[0] == 2


# --- second stage: BLOCKED_PATTERNS_EXTRA ---------------------------------------------------


def test_s13_invalid_pattern_exits_2_without_echoing_it(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "clean\n"})
    monkeypatch.setenv(sbt.PATTERNS_ENV, "okpattern\n(unclosed[zq")
    code, out, err = run("--repo", repo, "--require-key")
    assert code == 2
    assert "pattern #2 invalid" in err
    assert "unclosed" not in out + err
    assert "okpattern" not in out + err


def test_s14_pattern_matching_empty_string_fails_closed(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "clean\n"})
    monkeypatch.setenv(sbt.PATTERNS_ENV, "x*")
    code, _, err = run("--repo", repo, "--require-key")
    assert code == 2
    assert "pattern #1" in err


def test_s15_pattern_hit_reports_index_only(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "ok\nthe GLOBEXWIDGETPLAN file\n"})
    monkeypatch.setenv(sbt.PATTERNS_ENV, "zzzq\n\nglobexwidget\n")
    code, out, err = run("--repo", repo, "--require-key")
    assert code == 1
    assert "a.txt:2:5: BLOCKED (pattern #2)\n" in out
    assert no_term_in(out + err)


def test_s16_pattern_stage_covers_lines_over_10000_chars(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    line = "x" * 15_000 + "globexwidget" + "y" * 15_000
    repo = make_repo(tmp_path / "r", {"a.txt": line + "\n"})
    monkeypatch.setenv(sbt.PATTERNS_ENV, "globexwidget")
    code, out, _ = run("--repo", repo, "--require-key")
    assert code == 1
    assert out.count(": BLOCKED (") == 1
    assert "a.txt:1:15001: BLOCKED (pattern #1)" in out


def test_s17_empty_patterns_secret_is_skipped_with_notice(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "clean\n"})
    code, out, err = run("--repo", repo, "--require-key")
    assert code == 0
    assert "pattern stage skipped" in out + err


# --- canary --------------------------------------------------------------------------------


def canary_repo(
    root: Path, canary: str, line: int = 2, extra: Mapping[str, str] | None = None
) -> Path:
    expected = {"path": CANARY_TXT, "line": line, "kind": "canary", "count": 1}
    files = {
        CANARY_TXT: f"canary fixture\n{disguise(canary)}\n",
        EXPECTED_JSON: json.dumps(expected),
    }
    return make_repo(root, {**files, **(extra or {})})


@pytest.fixture
def canary(key: bytes, digests: Path) -> str:
    word = new_canary()
    digests.write_text(
        "".join(f"{x}\n" for x in digest_lines(key, canaries=(word,))), encoding="utf-8"
    )
    return word


def test_s18_canary_found_once_and_repo_clean_passes(run: Run, tmp_path: Path, canary: str) -> None:
    repo = canary_repo(tmp_path / "r", canary)
    code, out, err = run("--repo", repo, "--require-key", "--canary", repo / EXPECTED_JSON)
    assert (code, err) == (0, "")
    assert "canary 1/1" in out
    assert canary not in out.lower()


def test_s19_canary_on_wrong_line_fails_closed(run: Run, tmp_path: Path, canary: str) -> None:
    repo = canary_repo(tmp_path / "r", canary, line=3)
    code, _, err = run("--repo", repo, "--require-key", "--canary", repo / EXPECTED_JSON)
    assert code == 2
    assert "canary" in err


def test_s20_canary_not_enrolled_fails_closed(run: Run, tmp_path: Path) -> None:
    repo = canary_repo(tmp_path / "r", new_canary())
    assert run("--repo", repo, "--require-key", "--canary", repo / EXPECTED_JSON)[0] == 2


@pytest.mark.parametrize(
    "expected",
    [
        {"path": CANARY_TXT, "line": 2, "kind": "canary"},
        {"path": CANARY_TXT, "line": "2", "kind": "canary", "count": 1},
        {"path": CANARY_TXT, "line": 2, "kind": "term", "count": 1},
        {"path": CANARY_TXT, "line": 2, "kind": "canary", "count": 1, "x": 1},
        [],
    ],
)
def test_s21_malformed_expected_json_fails_closed(
    run: Run, tmp_path: Path, canary: str, expected: object
) -> None:
    repo = canary_repo(tmp_path / "r", canary)
    (repo / EXPECTED_JSON).write_text(json.dumps(expected), encoding="utf-8")
    assert run("--repo", repo, "--require-key", "--canary", repo / EXPECTED_JSON)[0] == 2


def test_s22_canary_anywhere_else_is_a_hit(run: Run, tmp_path: Path, canary: str) -> None:
    repo = canary_repo(tmp_path / "r", canary, extra={"docs/x.md": f"oops {canary}\n"})
    code, out, _ = run("--repo", repo, "--require-key", "--canary", repo / EXPECTED_JSON)
    assert code == 1
    assert "docs/x.md:1:6: BLOCKED" in out


def test_s23_work_copy_of_canary_file_is_still_scanned(
    run: Run, tmp_path: Path, canary: str
) -> None:
    """CI layout: the expected file and canary come from ./trusted; ./work is data only."""
    trusted = canary_repo(tmp_path / "trusted", canary)
    work = canary_repo(tmp_path / "work", canary)
    with (work / CANARY_TXT).open("a", encoding="utf-8") as fh:
        fh.write("Globex\n")
    git(work, "commit", "-qam", "edit")
    code, out, _ = run("--repo", work, "--require-key", "--canary", trusted / EXPECTED_JSON)
    assert code == 1
    assert f"{CANARY_TXT}:3:1: BLOCKED" in out


# --- CI metadata (GITHUB_EVENT_PATH) and history ------------------------------------------


@pytest.fixture
def pr_repo(tmp_path: Path) -> tuple[Path, str, str]:
    repo = make_repo(tmp_path / "r", {"a.txt": "base\n"}, message="base commit")
    base = git(repo, "rev-parse", "HEAD").strip()
    (repo / "a.txt").write_text("head\n", encoding="utf-8")
    git(repo, "commit", "-qam", "head commit")
    return repo, base, git(repo, "rev-parse", "HEAD").strip()


SendEvent = Callable[[str, object], None]


@pytest.fixture
def send_event(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SendEvent:
    def _send(name: str, event: object) -> None:
        path = tmp_path / "event.json"
        path.write_text(json.dumps(event), encoding="utf-8")
        monkeypatch.setenv("GITHUB_EVENT_NAME", name)
        monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))

    return _send


def pr_event(base_sha: str, head_sha: str, **over: object) -> dict[str, object]:
    pr: dict[str, object] = {"title": "t", "body": None, "head": {"ref": "eng/x", "sha": head_sha}}
    pr["base"] = {"sha": base_sha}
    pr.update(over)
    return {"pull_request": pr}


PR_FIELDS = {
    "title": ("Add Globex data", "<pr-title>:1:5"),
    "body": ("ok\n\nfrom acme-widgets", "<pr-body>:3:6"),
    "ref": ("eng/globex-plan", "<head-ref>:1:5"),
}


@pytest.mark.parametrize("field", sorted(PR_FIELDS))
def test_s24_ci_pull_request_metadata_is_scanned(
    run: Run, send_event: SendEvent, pr_repo: tuple[Path, str, str], field: str
) -> None:
    repo, base, head = pr_repo
    value, label = PR_FIELDS[field]
    over: dict[str, object] = {field: value}
    if field == "ref":
        over = {"head": {"ref": value, "sha": head}}
    send_event("pull_request", pr_event(base, head, **over))
    code, out, err = run("--repo", repo, "--require-key", "--ci")
    assert code == 1
    assert f"{label}: BLOCKED" in out
    assert no_term_in(out + err)


def test_s25_ci_pull_request_commit_messages_are_scanned(
    run: Run, send_event: SendEvent, pr_repo: tuple[Path, str, str]
) -> None:
    repo, base, head = pr_repo
    send_event("pull_request", pr_event(base, head))
    assert run("--repo", repo, "--require-key", "--ci")[0] == 0
    (repo / "a.txt").write_text("again\n", encoding="utf-8")
    git(repo, "commit", "-qam", "tweak\n\nfor GLOBEX")
    head2 = git(repo, "rev-parse", "HEAD").strip()
    send_event("pull_request", pr_event(base, head2))
    code, out, err = run("--repo", repo, "--require-key", "--ci")
    assert code == 1
    assert f"<commit {head2[:7]}>:3:5: BLOCKED" in out
    assert no_term_in(out + err)


def test_s26_ci_push_commit_messages_are_scanned(
    run: Run, tmp_path: Path, send_event: SendEvent
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "x\n"})
    sha = "ab" * 20
    event = {"commits": [{"id": sha, "message": "feat: add GlobexCorp"}], "head_commit": None}
    send_event("push", event)
    code, out, _ = run("--repo", repo, "--require-key", "--ci")
    assert code == 1
    assert f"<commit {sha[:7]}>:1:11: BLOCKED" in out


def test_s27_ci_without_event_file_fails_closed(run: Run, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "x\n"})
    assert run("--repo", repo, "--require-key", "--ci")[0] == 2


def test_s28_all_history_messages_covers_commits_and_annotated_tags(
    run: Run, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "r", {"a.txt": "x\n"}, message="first\n\nabout acme widgets")
    (repo / "a.txt").write_text("y\n", encoding="utf-8")
    git(repo, "commit", "-qam", "second")
    assert run("--repo", repo, "--require-key")[0] == 0
    code, out, err = run("--repo", repo, "--require-key", "--all-history-messages")
    assert code == 1
    assert out.count(": BLOCKED (") == 1
    clean = make_repo(tmp_path / "c", {"a.txt": "x\n"})
    git(clean, "tag", "-a", "v0", "-m", "release for Globex")
    git(clean, "tag", "light-globex")  # lightweight: no message to scan
    code, out, err = run("--repo", clean, "--require-key", "--all-history-messages")
    assert code == 1
    assert out.count(": BLOCKED (") == 1
    assert "<tag " in out
    assert no_term_in(out + err)


# --- enroll --------------------------------------------------------------------------------


def feed(monkeypatch: pytest.MonkeyPatch, answers: list[str]) -> None:
    it = iter(answers)
    monkeypatch.setattr("getpass.getpass", lambda _prompt="": next(it))


@pytest.fixture
def fx(tmp_path: Path) -> tuple[Path, str]:
    """A repo holding a fresh canary fixture, and that canary."""
    word = new_canary()
    return canary_repo(tmp_path / "fx", word), word


def test_s29_enroll_writes_sorted_digests_only(
    run: Run, tmp_path: Path, key: bytes, monkeypatch: pytest.MonkeyPatch, fx: tuple[Path, str]
) -> None:
    repo, word = fx
    target = tmp_path / "new.hmac"
    flags = ("--digests", target, "--canary", repo / EXPECTED_JSON)
    feed(monkeypatch, ["Acme Widgets", "Globex", ""])
    code, out, err = run("enroll", *flags)
    assert code == 0
    assert target.read_text(encoding="utf-8").splitlines() == digest_lines(key, canaries=(word,))
    assert no_term_in(out + err + target.read_text(encoding="utf-8"))
    assert word not in out + err
    assert "1 canary and 3 term digest(s)" in out
    before = target.read_text(encoding="utf-8")
    feed(monkeypatch, ["ACME-widgets", ""])
    code, out, _ = run("enroll", *flags)
    assert (code, target.read_text(encoding="utf-8")) == (0, before)
    assert "already enrolled, skipped" in out
    extra = new_canary()
    feed(monkeypatch, [extra, ""])
    assert run("enroll", *flags, "--kind", "canary")[0] == 0
    assert f"{hmac_hex(key, extra)} canary" in target.read_text(encoding="utf-8").splitlines()


def test_s29b_canary_is_auto_enrolled_once(
    run: Run, key: bytes, digests: Path, monkeypatch: pytest.MonkeyPatch, fx: tuple[Path, str]
) -> None:
    repo, word = fx
    flags = ("--digests", digests, "--canary", repo / EXPECTED_JSON)
    for new in (1, 0):
        feed(monkeypatch, [""])
        code, out, err = run("enroll", *flags)
        assert code == 0
        assert f"{new} new digest(s); the file has 1 canary and 3 term" in out
        assert word not in out + err
    assert digests.read_text(encoding="utf-8").splitlines() == digest_lines(key, canaries=(word,))


def test_s29c_blank_line_ends_the_prompts(
    run: Run, tmp_path: Path, key: bytes, monkeypatch: pytest.MonkeyPatch, fx: tuple[Path, str]
) -> None:
    repo, word = fx
    target = tmp_path / "new.hmac"
    feed(monkeypatch, ["  ", "zorblax"])
    assert run("enroll", "--digests", target, "--canary", repo / EXPECTED_JSON)[0] == 0
    assert target.read_text(encoding="utf-8").splitlines() == [f"{hmac_hex(key, word)} canary"]


def test_s30_enroll_reprompts_for_entries_outside_1_to_5_tokens(
    run: Run, tmp_path: Path, key: bytes, monkeypatch: pytest.MonkeyPatch, fx: tuple[Path, str]
) -> None:
    repo, word = fx
    target = tmp_path / "new.hmac"
    bad = ["zorblax a b c d e", "---", "\u4e2d\u6587"]
    feed(monkeypatch, [*bad, "Zorblax quuxle", ""])
    code, out, err = run("enroll", "--digests", target, "--canary", repo / EXPECTED_JSON)
    assert code == 0
    assert "that entry has 6 words; max is 5 - try again" in out
    assert out.count("that entry has no letters or digits - try again") == 2
    expected = digest_lines(key, terms=("zorblax quuxle",), canaries=(word,))
    assert target.read_text(encoding="utf-8").splitlines() == expected
    assert not any(t in out + err for t in [*bad, "zorblax", "quuxle"])


def test_s30b_enroll_needs_a_good_key_and_skips_kind_conflicts(
    run: Run,
    key: bytes,
    digests: Path,
    monkeypatch: pytest.MonkeyPatch,
    fx: tuple[Path, str],
) -> None:
    repo, word = fx
    flags = ("--digests", digests, "--canary", repo / EXPECTED_JSON)
    feed(monkeypatch, ["globex", ""])
    code, out, _ = run("enroll", *flags, "--kind", "canary")
    assert (code, "already enrolled, skipped" in out) == (0, True)
    assert digests.read_text(encoding="utf-8").splitlines() == digest_lines(key, canaries=(word,))
    target = digests.with_name("x.hmac")
    for bad in ("ab" * 31, "zz" * 32, ""):
        monkeypatch.setenv(sbt.KEY_ENV, bad)
        for command in ("enroll", "setup"):
            feed(monkeypatch, ["zorblax", ""])
            code, _, err = run(command, "--digests", target, "--canary", repo / EXPECTED_JSON)
            assert (code, "FAIL CLOSED" in err) == (2, True)
    assert not target.exists()


@pytest.mark.usefixtures("key")
@pytest.mark.parametrize("line", ["zorblax quuxle", "--"])
def test_s30c_canary_line_that_is_not_one_word_fails_closed(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, line: str
) -> None:
    fixture = tmp_path / "fx"
    fixture.mkdir()
    (fixture / "canary.txt").write_text(f"canary fixture\n{line}\n", encoding="utf-8")
    expected = {"path": CANARY_TXT, "line": 2, "kind": "canary", "count": 1}
    (fixture / "canary.expected.json").write_text(json.dumps(expected), encoding="utf-8")
    feed(monkeypatch, [""])
    target = tmp_path / "x.hmac"
    code, out, err = run(
        "enroll", "--digests", target, "--canary", fixture / "canary.expected.json"
    )
    assert (code, target.exists()) == (2, False)
    assert "zorblax" not in out + err


def test_s30d_canary_enrolled_as_a_term_fails_closed(
    run: Run, tmp_path: Path, key: bytes, monkeypatch: pytest.MonkeyPatch, fx: tuple[Path, str]
) -> None:
    repo, word = fx
    target = tmp_path / "x.hmac"
    target.write_text(f"{hmac_hex(key, word)} term\n", encoding="utf-8")
    feed(monkeypatch, [""])
    assert run("enroll", "--digests", target, "--canary", repo / EXPECTED_JSON)[0] == 2


# --- setup ---------------------------------------------------------------------------------


def test_s30e_setup_replaces_the_old_file_and_runs_the_check(
    run: Run, tmp_path: Path, key: bytes, digests: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    word = new_canary()
    repo = canary_repo(tmp_path / "r", word)
    old_key = secrets.token_bytes(32)
    digests.write_text("".join(f"{x}\n" for x in digest_lines(old_key)), encoding="utf-8")
    before = digests.read_text(encoding="utf-8")
    flags = ("--digests", digests, "--canary", repo / EXPECTED_JSON, "--repo", repo)
    feed(monkeypatch, ["zorblax", ""])
    code, _, err = run("setup", *flags)
    assert (code, "--replace" in err, digests.read_text(encoding="utf-8")) == (2, True, before)
    listing = sorted(tmp_path.iterdir())
    feed(monkeypatch, ["zorblax", "zorblax", ""])
    code, out, err = run("setup", *flags, "--replace")
    assert code == 0, err
    assert "canary 1/1" in out
    assert "setup: check PASSED" in out
    assert "already enrolled, skipped" in out
    expected = digest_lines(key, terms=("zorblax",), canaries=(word,))
    assert digests.read_text(encoding="utf-8").splitlines() == expected
    assert sorted(tmp_path.iterdir()) == listing  # no backup or temp file left behind
    assert not any(t in out + err for t in (word, "zorblax"))


def test_s30f_setup_reports_a_failing_check(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fx: tuple[Path, str]
) -> None:
    repo, word = fx
    hit = canary_repo(tmp_path / "hit", word, extra={"notes.txt": "a Zorblax here\n"})
    target = tmp_path / "x.hmac"
    for where, code in ((hit, 1), (tmp_path / "not-a-repo", 2)):
        feed(monkeypatch, ["zorblax", ""])
        flags = ("--digests", target, "--canary", repo / EXPECTED_JSON, "--repo", where)
        result, out, _ = run("setup", *flags, "--replace")
        assert (result, f"setup: check FAILED (exit {code})" in out) == (code, True)
        assert "zorblax" not in out.lower()


# --- clean interpreter, as CI runs it --------------------------------------------------------

_STDLIB_PROBE = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("scan_blocked_terms", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules["scan_blocked_terms"] = module
spec.loader.exec_module(module)
bad = sorted(m for m in sys.modules if m.split(".")[0] not in sys.stdlib_module_names
             and m not in ("__main__", "scan_blocked_terms"))
print(",".join(bad))
"""


def test_s31_stdlib_only_in_a_clean_interpreter() -> None:
    done = subprocess.run(  # noqa: S603 - this interpreter, fixed probe
        [sys.executable, "-I", "-S", "-c", _STDLIB_PROBE, str(SCANNER)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert done.stdout.strip() == ""


def test_s31b_ci_command_line_end_to_end(
    tmp_path: Path, key: bytes, canary: str, digests: Path
) -> None:
    repo = canary_repo(tmp_path / "r", canary)
    argv = [sys.executable, "-I", "-S", str(SCANNER), "--repo", str(repo), "--require-key"]
    argv += ["--canary", str(repo / EXPECTED_JSON), "--digests", str(digests)]
    env = {sbt.KEY_ENV: key.hex(), "PATH": "/usr/bin:/bin"}
    done = subprocess.run(argv, check=False, capture_output=True, text=True, env=env)  # noqa: S603
    assert done.returncode == 0, done.stderr
    (repo / "b.txt").write_text("Globex\n", encoding="utf-8")
    git(repo, "add", "b.txt")
    done = subprocess.run(argv, check=False, capture_output=True, text=True, env=env)  # noqa: S603
    assert done.returncode == 1
    assert "b.txt:1:1: BLOCKED" in done.stdout
