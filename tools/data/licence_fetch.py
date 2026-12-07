"""The licence phase of the GitHub pull (plan §4.4; T1 eligibility steps 1 to 3). Stdlib only.

One cheap GraphQL query per candidate repository reads `isFork`, `isArchived` and GitHub's detected
`licenseInfo.spdxId`. A repository passes when it is neither a fork nor archived and its licence is
on T1's allowlist, compared so that `-only` and `-or-later` variants match. `NOASSERTION`, `OTHER`
and no licence are excluded. GitHub's exact identifier strings are UNVERIFIED. `gh_pull.py` runs the
query and keeps every answer, with its time, in the pull ledger.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

QUERY = """query($owner: String!, $name: String!) {
  rateLimit { limit cost remaining resetAt }
  repository(owner: $owner, name: $name) { isFork isArchived licenseInfo { spdxId } }
}"""

ALLOWLIST = frozenset(
    {
        "mit",
        "apache-2.0",
        "bsd-2-clause",
        "bsd-3-clause",
        "isc",
        "0bsd",
        "unlicense",
        "mpl-2.0",
        "epl-2.0",
        "lgpl-2.1",
        "lgpl-3.0",
        "gpl-2.0",
        "gpl-3.0",
        "agpl-3.0",
    }
)


@dataclass(frozen=True)
class Licence:
    is_fork: bool
    is_archived: bool
    spdx: str | None


def normalize(spdx: str) -> str:
    """Lower-cased, with any `-only`, `-or-later` or trailing `+` removed."""
    text = spdx.strip().casefold()
    for suffix in ("-or-later", "-only", "+"):
        text = text.removesuffix(suffix)
    return text


def allowed(spdx: str | None) -> bool:
    return bool(spdx) and normalize(spdx or "") in ALLOWLIST


def parse(data: Mapping[str, Any]) -> Licence | None:
    """The licence facts in a response's `data`, or None if the repository did not resolve."""
    repo = data.get("repository")
    if repo is None:
        return None
    info = repo.get("licenseInfo") or {}
    return Licence(
        is_fork=bool(repo["isFork"]), is_archived=bool(repo["isArchived"]), spdx=info.get("spdxId")
    )


def passes(licence: Licence) -> bool:
    return not licence.is_fork and not licence.is_archived and allowed(licence.spdx)
