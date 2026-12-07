"""Pre-registered tests for tools/data/licence_fetch.py (plan §4.4, T1 eligibility step 3, W1-26).

IDs L-01..L-03. No test touches the network.
"""

import pytest
from tools.data import licence_fetch as lf


@pytest.mark.parametrize(
    ("spdx", "expected"),
    [
        ("MIT", True),
        ("Apache-2.0", True),
        ("apache-2.0", True),
        ("GPL-3.0-or-later", True),
        ("GPL-2.0-only", True),
        ("LGPL-2.1-or-later", True),
        ("AGPL-3.0", True),
        ("0BSD", True),
        ("Unlicense", True),
        ("BSD-4-Clause", False),
        ("CC-BY-4.0", False),
        ("NOASSERTION", False),
        ("OTHER", False),
        ("", False),
        (None, False),
    ],
)
def test_l01_allowlist_matches_t1_with_only_and_or_later_variants(
    spdx: str | None, *, expected: bool
) -> None:
    assert lf.allowed(spdx) is expected


def test_l02_a_null_repository_parses_as_gone() -> None:
    assert lf.parse({"rateLimit": {}, "repository": None}) is None
    licence = lf.parse(
        {"repository": {"isFork": False, "isArchived": True, "licenseInfo": {"spdxId": "MIT"}}}
    )
    assert licence == lf.Licence(is_fork=False, is_archived=True, spdx="MIT")
    assert lf.parse(
        {"repository": {"isFork": False, "isArchived": False, "licenseInfo": None}}
    ) == (lf.Licence(is_fork=False, is_archived=False, spdx=None))


@pytest.mark.parametrize(
    ("licence", "expected"),
    [
        (lf.Licence(is_fork=False, is_archived=False, spdx="MIT"), True),
        (lf.Licence(is_fork=True, is_archived=False, spdx="MIT"), False),
        (lf.Licence(is_fork=False, is_archived=True, spdx="MIT"), False),
        (lf.Licence(is_fork=False, is_archived=False, spdx="OTHER"), False),
        (lf.Licence(is_fork=False, is_archived=False, spdx=None), False),
    ],
)
def test_l03_passes_needs_no_fork_no_archive_and_an_allowed_licence(
    licence: lf.Licence, *, expected: bool
) -> None:
    assert lf.passes(licence) is expected
