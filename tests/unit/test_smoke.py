"""Smoke tests for the package skeleton."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

import bindline
from bindline import cli


def test_version_is_exposed() -> None:
    assert isinstance(bindline.__version__, str)
    assert bindline.__version__


def test_cli_version_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--version"]) == 0
    assert capsys.readouterr().out == f"bindline {bindline.__version__}\n"


def test_cli_without_arguments_exits_zero() -> None:
    assert cli.main([]) == 0


@given(st.text())
def test_utf8_round_trip(text: str) -> None:
    assert text.encode("utf-8").decode("utf-8") == text
