"""Pre-registered property tests for the blocked-terms scanner (plan §1.9). IDs P-01..P-04.

Terms are random lowercase words, enrolled under a random key built in the test.
"""

import contextlib
import io
import json
import re
import secrets
import shutil
import string
import subprocess
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tools import scan_blocked_terms as sbt

KEY = secrets.token_bytes(32)
WORD = st.text(alphabet=string.ascii_lowercase, min_size=4, max_size=8)
TERM = st.lists(WORD, min_size=1, max_size=3)
SEPARATORS = ["", " ", "-", "_", ".", "/", "\n", "  \t"]
CASES = [str.lower, str.upper, str.title]


def scanner_for(words: list[str]) -> sbt.Scanner:
    table = {sbt.digest(KEY, r): (1, "term") for r in sbt.renderings(" ".join(words))}
    return sbt.Scanner(KEY, table, [])


def fullwidth(text: str) -> str:
    return "".join(chr(ord(c) + 0xFEE0) if c.isascii() and c.isalnum() else c for c in text)


@st.composite
def spelling(draw: st.DrawFn, words: list[str]) -> str:
    """One spelling of the term: per-word case, separators, compatibility forms, diacritics."""
    parts = [draw(st.sampled_from(CASES))(w) for w in words]
    out = parts[0]
    for part in parts[1:]:
        out += draw(st.sampled_from(SEPARATORS)) + part
    if draw(st.booleans()):
        out = fullwidth(out)
    if draw(st.booleans()):
        out = "".join(c + "́" if c.isalpha() and draw(st.booleans()) else c for c in out)
    return out


@given(st.data(), TERM, st.sampled_from([" ", "\n", ". ", "(", '"']))
def test_p01_every_spelling_is_a_hit(data: st.DataObject, words: list[str], edge: str) -> None:
    text = f"before{edge}{data.draw(spelling(words))}{edge}after"
    assert scanner_for(words).scan_text("f", text)


@given(
    WORD, st.text(alphabet=string.ascii_lowercase, min_size=1, max_size=3), st.sampled_from("ab")
)
def test_p02_glued_lowercase_letters_are_not_hits(word: str, glue: str, side: str) -> None:
    text = f"{glue}{word}" if side == "a" else f"{word}{glue}"
    assert scanner_for([word]).scan_text("f", f"x {text} y") == []


@pytest.fixture(scope="module")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("props") / "r"
    root.mkdir()
    (root / "a.txt").write_text("clean\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "a.txt"]):
        subprocess.run([shutil.which("git") or "git", "-C", str(root), *args], check=True)  # noqa: S603
    return root


@given(st.data(), st.lists(WORD, min_size=2, max_size=3), st.text(max_size=40))
def test_p03_matched_text_never_reaches_stdout_or_stderr(
    repo: Path, data: st.DataObject, words: list[str], noise: str
) -> None:
    written = data.draw(spelling(words))
    digests = repo.parent / "d.hmac"
    lines = sorted({f"{sbt.digest(KEY, r)} term" for r in sbt.renderings(" ".join(words))})
    digests.write_text("".join(f"{x}\n" for x in lines), encoding="utf-8")
    event = repo.parent / "event.json"
    message = f"{noise} {written} {noise}"
    event.write_text(json.dumps({"commits": [{"id": "0" * 40, "message": message}]}))
    env = {sbt.KEY_ENV: KEY.hex(), "GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_PATH": str(event)}
    out, err = io.StringIO(), io.StringIO()
    with pytest.MonkeyPatch.context() as mp:
        for name, value in env.items():
            mp.setenv(name, value)
        mp.setenv(sbt.PATTERNS_ENV, "q{30}")  # set, so no notice text; a hit is harmless
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sbt.main(["--repo", str(repo), "--digests", str(digests), "--ci"])
    shown = (out.getvalue() + err.getvalue()).lower()
    assert code == 1
    assert "".join(words) not in shown
    assert written.lower() not in shown


@given(st.text())
def test_p04_tokens_are_ascii_alnum_with_ordered_offsets(text: str) -> None:
    # Non-decreasing, not strictly increasing: one source character can fold to two tokens
    # (U+00BC VULGAR FRACTION ONE QUARTER -> "1", "4"), found by this test on its first run.
    tokens = sbt.tokenize(text)
    assert all(re.fullmatch(r"[a-z0-9]+", t) for t, _ in tokens)
    offsets = [i for _, i in tokens]
    assert offsets == sorted(offsets)
    assert all(0 <= i < len(text) for i in offsets)
