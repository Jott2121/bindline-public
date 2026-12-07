"""Pre-registered tests for tools/receipts_check.py (plan §1.11, W1-13). IDs R-01..R-10."""

import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tools import receipts_check as rc

REPO = Path(rc.__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures" / "receipts"
RECEIPT = json.loads((FIXTURES / "receipts" / "fx-count.json").read_text(encoding="utf-8"))
SOURCES = "sources:\n  - id: ok\n    status: VERIFIED\n  - id: draft\n    status: UNVERIFIED\n"

Run = Callable[..., tuple[int, str, str]]


@pytest.fixture
def run(capsys: pytest.CaptureFixture[str]) -> Run:
    def _run(*args: str) -> tuple[int, str, str]:
        code = rc.main(list(args))
        out, err = capsys.readouterr()
        return code, out, err

    return _run


def make_root(
    tmp_path: Path,
    receipts: dict[str, str] | None = None,
    sources: str = SOURCES,
    config: str | None = 'public_paths = ["doc.md"]\n',
    doc: str = "no numbers here\n",
) -> Path:
    """A throwaway repository root: receipts/, docs/sources.yaml and doc.md."""
    (tmp_path / "receipts").mkdir()
    (tmp_path / "docs").mkdir()
    for rid, body in (receipts or {"good": json.dumps(RECEIPT)}).items():
        (tmp_path / "receipts" / f"{rid}.json").write_text(body, encoding="utf-8")
    if config is not None:
        (tmp_path / "receipts" / "receipts.toml").write_text(config, encoding="utf-8")
    (tmp_path / "docs" / "sources.yaml").write_text(sources, encoding="utf-8")
    (tmp_path / "doc.md").write_text(doc, encoding="utf-8")
    return tmp_path


def reported_lines(err: str, label: str) -> set[int]:
    return {int(e[len(label) + 1 :].split(":")[0]) for e in err.splitlines() if e.startswith(label)}


def test_r01_the_repository_public_files_pass(run: Run) -> None:
    code, out, err = run()
    assert (code, err) == (0, "")
    assert out.startswith("receipts: clean")


def test_r02_traced_fixture_passes(run: Run) -> None:
    code, out, err = run("--root", str(FIXTURES))
    assert (code, err) == (0, "")
    assert out.startswith("receipts: clean")


def test_r03_every_digit_line_of_the_untraced_fixture_is_reported(run: Run) -> None:
    path = FIXTURES / "untraced.md"
    code, _, err = run("--root", str(FIXTURES), str(path))
    assert code == 1
    lines = path.read_text(encoding="utf-8").splitlines()
    expected = {n for n, line in enumerate(lines, 1) if any(c.isdigit() for c in line)}
    assert reported_lines(err, str(path)) == expected


@pytest.mark.parametrize("text", ["0.9", "12.0", "a ratio of 0.9 here"])
def test_r04_a_bare_number_fails(run: Run, tmp_path: Path, text: str) -> None:
    path = tmp_path / "x.md"
    path.write_text(f"{text}\n", encoding="utf-8")
    code, _, err = run("--root", str(FIXTURES), str(path))
    assert code == 1
    assert f"{path}:1:" in err
    assert "untraced number" in err


ALLOWED = [
    "In 2026, and in 1900 and 2099.",
    "Decided on 2026-10-18.",
    "Frozen at 2026-10-22T18:00:00Z or 2026-10-22T20:00:00+02:00.",
    "Pinned at v0.13.1 and v2.",
    "See §1.11, §§2.1\u20132.3 and § 4.",  # en dash
    "T1, K6, K6\u2032, M8, ADR-0001, PR-03, W1-13, A-05a and S-31b.",
    "Licence: Apache-2.0",
    "1. first ordinal",
    "  2) nested ordinal",
]


@pytest.mark.parametrize("line", ALLOWED)
def test_r05_allowlisted_tokens_pass_without_a_tag(run: Run, tmp_path: Path, line: str) -> None:
    root = make_root(tmp_path, doc=f"{line}\n")
    code, _, err = run("--root", str(root))
    assert (code, err) == (0, "")


NEAR_MISSES = [
    "Year 1899.",
    "Year 2100.",
    "On 2026-13-45.",
    "Version 1.2.3.",
    "A sha256 digest.",
    "The step lowercase-0.9.",
    "See item 3. mid-line.",
    "Built for x86.",
    "Saved 40h.",
    "Worth $1.2M.",
    "Up 30%.",
]


@pytest.mark.parametrize("line", NEAR_MISSES)
def test_r05b_near_misses_fail(run: Run, tmp_path: Path, line: str) -> None:
    root = make_root(tmp_path, doc=f"{line}\n")
    code, _, err = run("--root", str(root))
    assert code == 1
    assert "doc.md:1:" in err


def test_r06_versions_pass_only_inside_a_toml_fence(run: Run, tmp_path: Path) -> None:
    doc = "\n".join(
        [
            "```toml",
            'version = "0.1.0"',
            'dependencies = ["pydantic>=2,<3"]',
            'requires-python = ">=3.12,<3.13"',
            "size = 130960",
            "```",
            "```sh",
            "uv run tool --ratio 0.9",
            "```",
        ]
    )
    root = make_root(tmp_path, doc=f"{doc}\n")
    code, _, err = run("--root", str(root))
    assert code == 1
    assert reported_lines(err, "doc.md") == {5, 8}


def test_r07_valid_tags_trace_the_line(run: Run, tmp_path: Path) -> None:
    root = make_root(tmp_path, doc="It saved 40h [r:good].\nRatio 0.9 [s:ok] [r:good].\n")
    code, out, err = run("--root", str(root))
    assert (code, err) == (0, "")
    assert out.startswith("receipts: clean")


BAD_TAG_LINES = {
    "missing-receipt": "It saved 40h [r:absent].",
    "unverified-source": "Ratio 0.9 [s:draft].",
    "unknown-source": "Ratio 0.9 [s:nowhere].",
    "bad-id": "Ratio 0.9 [r:Bad_Id].",
    "one-bad-of-two": "Ratio 0.9 [r:good] [s:draft].",
}


@pytest.mark.parametrize("line", BAD_TAG_LINES.values(), ids=list(BAD_TAG_LINES))
def test_r07b_unresolved_tags_fail(run: Run, tmp_path: Path, line: str) -> None:
    root = make_root(tmp_path, doc=f"{line}\n")
    code, _, err = run("--root", str(root))
    assert code == 1
    assert "doc.md:1:" in err


def receipt_with(**change: object) -> str:
    body: dict[str, object] = {**RECEIPT, **change}
    return json.dumps({k: v for k, v in body.items() if v is not None})


BAD_RECEIPTS = {
    "not-json": "{",
    "not-object": "[]",
    "missing-command": receipt_with(command=None),
    "empty-command": receipt_with(command=""),
    "extra-key": receipt_with(extra="x"),
    "short-commit": receipt_with(commit="14b01b4"),
    "upper-commit": receipt_with(commit=RECEIPT["commit"].upper()),
    "bad-sha256": receipt_with(output_sha256="00"),
    "naive-time": receipt_with(created_utc="2026-10-18T21:13:00"),
    "offset-time": receipt_with(created_utc="2026-10-18T21:13:00+00:00"),
    "bad-time": receipt_with(created_utc="yesterday"),
}


@pytest.mark.parametrize("body", BAD_RECEIPTS.values(), ids=list(BAD_RECEIPTS))
def test_r08_malformed_receipts_do_not_trace(run: Run, tmp_path: Path, body: str) -> None:
    root = make_root(tmp_path, receipts={"good": body}, doc="It saved 40h [r:good].\n")
    code, _, err = run("--root", str(root))
    assert code == 1
    assert "malformed" in err


BAD_CONFIGS = {
    "invalid-toml": "public_paths = [",
    "no-paths": 'other = ["doc.md"]\n',
    "not-a-list": 'public_paths = "doc.md"\n',
    "not-strings": "public_paths = [1]\n",
    "unknown-key": 'public_paths = ["doc.md"]\nextra = 1\n',
    "outside-root": 'public_paths = ["../doc.md"]\n',
    "absolute": 'public_paths = ["/etc/hostname"]\n',
    "missing-file": 'public_paths = ["absent.md"]\n',
}


@pytest.mark.parametrize("config", BAD_CONFIGS.values(), ids=list(BAD_CONFIGS))
def test_r09_bad_config_fails_closed(run: Run, tmp_path: Path, config: str) -> None:
    root = make_root(tmp_path, config=config)
    code, _, err = run("--root", str(root))
    assert code == 2
    assert err.startswith("receipts: ")


BAD_SOURCES = {
    "empty-file": "",
    "wrong-top": "items: []\n",
    "no-dash": "sources:\n    id: ok\n    status: VERIFIED\n",
    "missing-status": "sources:\n  - id: ok\n",
    "duplicate-id": "sources:\n" + "  - id: ok\n    status: VERIFIED\n" * 2,
    "trailing-junk": "sources: []\nmore: 1\n",
}


@pytest.mark.parametrize("sources", BAD_SOURCES.values(), ids=list(BAD_SOURCES))
def test_r09b_bad_sources_file_fails_closed(run: Run, tmp_path: Path, sources: str) -> None:
    root = make_root(tmp_path, sources=sources)
    code, _, err = run("--root", str(root))
    assert code == 2
    assert err.startswith("receipts: ")


def test_r09c_missing_config_or_file_fails_closed(run: Run, tmp_path: Path) -> None:
    root = make_root(tmp_path, config=None)
    assert run("--root", str(root))[0] == 2
    assert run("--root", str(root), str(tmp_path / "absent.md"))[0] == 2


def test_r09d_empty_sources_list_is_valid(run: Run, tmp_path: Path) -> None:
    root = make_root(tmp_path, sources="# none yet\nsources: []\n")
    assert run("--root", str(root))[0] == 0


CHECKER = rc.Checker(FIXTURES, rc.load_sources(FIXTURES / "docs" / "sources.yaml"))


@given(st.decimals(min_value=0, max_value=10**6, places=2, allow_nan=False, allow_infinity=False))
def test_r10_any_bare_decimal_is_untraced_and_a_valid_tag_traces_it(n: Decimal) -> None:
    assert CHECKER.check("x.md", f"a value of {n} here\n")
    assert CHECKER.check("x.md", f"a value of {n} here [r:fx-count]\n") == []
