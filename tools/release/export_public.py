"""Public export (ADR-0039 steps 2 to 5): a commit's tree as the fresh public repository holds it.

    uv run --locked python -m tools.release.export_public --commit SHA --out DIR [--repo SOURCE]

Writes into DIR the tree of SHA in the source repository (`--repo`, default this one), less the
exclusions, with the `ci.yml` variant, the wording rewrites and the scrubs applied, plus a
generated `PROVENANCE.md`. It writes nothing outside DIR; the lead makes the public commit
(ADR-0039 step 6), on top of the last public commit for an update (ADR-0041). In order:

1. Refusals on the inputs: DIR exists and is not an empty folder, or lies inside the source; the
   source working tree is dirty (untracked files count); SHA names no commit, or not HEAD, so the
   dirty check and the verify describe what is exported; an excluded path is not in SHA's tree.
2. `tools/prereg_freeze.py verify` in full mode on the source must exit 0 in state (c); then its
   `tags` command renders the tag block. Both run as subprocesses.
3. The withheld capture files' SHA-256, read with `git cat-file`, must equal the ones A-0006
   quotes on its lines 139-140. Their bytes are never written or printed.
4. The owner's names, read from SHA before anything is scrubbed and held in memory only (this
   file and its test hold none of them): the first name and the surname are the last two words of
   NOTICE's line 2, which must read `Copyright <year> <first name> <surname>`; the home-folder
   user name is the folder under `/Users` in the home paths of RUNBOOKS, which must name one.
5. `git archive SHA`, with each exclusion as an exclude pathspec so no excluded file is written,
   piped into `tar -x -C DIR`. A symlink in the result is refused.
6. Exact text edits, each required to match exactly once: the `ci.yml` variant (CI_EDITS, and the
   keyed `scan` job cut from its key to `ci-ok`'s, whose text must have SCAN_JOB_SHA256) and the
   wording rewrites (WORDING), and the private text Jeff had removed on 2026-12-07, "Fix and
   re-export" (PRIVATE): three local times that the TIME_SCRUBS patterns do not fit. ADR-0005's
   Context paragraph, which must have CONTEXT_SHA256, is replaced by NEUTRAL_0005, so this file
   never holds its text. SECURITY.md, whose source must have SECURITY_SHA256, is replaced whole by
   PUBLIC_SECURITY, without the private secrets inventory. The standard library has no YAML
   parser, so the variant gets a structural check (`ci_problems`); the test also parses it with
   PyYAML.
7. The scrubs (`scrubs`) over every text file (UTF-8 with no NUL byte) but the frozen ones, the
   paths `prereg/MANIFEST.sha256` lists; each must match at least once.
8. `PROVENANCE.md`, then the scan (`scan`) of every path and file in DIR, then provenance mode's
   checks on DIR (`prereg_freeze.provenance_problems`).

Every subprocess (git, tar, the freeze tool) gets the minimal environment `_env` builds, never
the caller's. A refusal exits 2 with one message on stderr, which never prints the owner's
surname or user name, and leaves DIR as it was found (absent, or empty). Exit 0 ok.

The scan refuses a symlink, and a binary file (a NUL byte, or not UTF-8) other than a gzip or a
zip whose decompressed contents are all text. The allowlist of other binaries is empty: `git
ls-files` holds none today besides the five `.gz` CI logs and `templates/plan.xlsx`, a zip. It
then runs the forbidden patterns, case-insensitive, over every relative path in DIR, the bytes
of every file, and the decompressed contents of each gzip and each zip member:
- the owner's surname and home-folder user name, as derived in step 4;
- a home-folder path: `/Users` or `/home`, a slash and a folder name, except the exact folder
  `someone` under `/Users` (the test fixtures) and `runner` under `/home` (the CI logs);
- Elon's target placeholder, ELON_PLACEHOLDER, outside RUNBOOKS, the two Mac runbooks, which
  record the private build's data sessions and use it for a role's address;
- an email address, except GitHub noreply addresses, addresses at the reserved example domains
  (RFC 2606 and 6761) and the transcript test's fixture `o'brien@x.org`. The licence text holds
  no address;
- the owner's local time zone (TIME_ZONE: its two daylight and standard abbreviations, the
  generic one and its name), except in the frozen files: the four frozen amendments A-0001 to
  A-0004 keep their original local times, since they are hash-locked, and PROVENANCE.md says so;
- that zone's UTC offsets, minus six or seven hours, with or without a colon, after a time with
  seconds or a space (UTC_OFFSET, so a window's end is not one), which only the tagger lines and
  two test timestamps held;
- the export key file's folder (KEY_FILE).
The time-zone and offset patterns are short, so they run over text only, never over a gzip's or a
zip's raw bytes, where they occur by chance. The one exemption is line 2 of the root NOTICE, the
copyright line of step 4, while it reads exactly so.

Replacement strings (`scrubs`, and WORDING): the clone `<your clone>`, the data root `<your data
root>`, any other path in the owner's home folder `~/`, then the export key file in that folder
`<your export key file>`, and the seven tagger lines `(tagger the repository owner, epoch <n>)`,
which drops the name (the full name, or the first name alone in ADR-0028 and ADR-0030) and the UTC
offset.
Local times go and the UTC time beside each stays (TIME_SCRUBS): a parenthesised local time
after a UTC time is removed, `<date> <local time>, <hh:mm> UTC` becomes `<date> <hh:mm> UTC`,
and a timestamp at the zone's offset is written for the same instant at +02:00. WORDING rewrites
README.md, WRITEUP.md and docs/guide/install.md. The first name stays. The frozen
`prereg/README.md` keeps `$HOME/.ssh/bindline_prereg`: it names no one's folder, and prereg/ is
frozen.
"""

import argparse
import functools
import gzip
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import zipfile
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

from bindline.prereg.manifest import MANIFEST, PreregError, parse_manifest
from tools import prereg_freeze as pf

REPO = Path(__file__).resolve().parents[2]
DESCRIPTION = "Export a commit as the public tree with PROVENANCE.md: exit 0 ok, 2 refused."
FREEZE = REPO / "tools" / "prereg_freeze.py"
ELON_PLACEHOLDER = "ELON" + "_TARGET"
WITHHELD = (
    "data-manifests/t2/cli/capture-20261115T150843Z.json",
    "data-manifests/t2/cli/capture-20261115T210423Z.json",
)
EXCLUDED = (
    *WITHHELD,
    "CLAUDE.md",
    ".claude",
    ".github/CODEOWNERS",
    ".github/dependabot.yml",
    ".github/workflows/main-audit.yml",
    ".github/workflows/t4.yml",
    "tools/blocked_terms.hmac",
)
FOLDERS = (".claude",)
A0006 = "prereg/amendments/A-0006-gate-first-scope.md"
A0006_LINES = (139, 140)
QUOTED = re.compile(r"\s*- `(capture-\d{8}T\d{6}Z\.json)`, `([0-9a-f]{64})`[.;]")
RUNBOOKS = ("docs/data/derived-export.md", "docs/data/mac-session.md")
CI = ".github/workflows/ci.yml"
CI_TOP = ["name", "on", "permissions", "concurrency", "defaults", "jobs"]
SCAN_START, SCAN_END = "\n  scan:\n", "\n  ci-ok:\n"
SCAN_JOB_SHA256 = "7d287856cad9cec3592d5ccf4f12b7fd786af4ce3b87d4d70e50d91793696144"
COPYRIGHT = re.compile(r"Copyright \d{4} (\S+) (\S+)")
RUNBOOK_HOME = re.compile(r"/[U]sers/([^/\s`'\"]+)/")
HOME_DIR = re.compile(rb"/([U]sers|[h]ome)/([^/\s\"'`)>\]]*)", re.IGNORECASE)
HOME_ALLOWED = {(b"users", b"someone"), (b"home", b"runner")}
GZIP, ZIP = b"\x1f\x8b", b"PK\x03\x04"
LOCAL = "M" + "T"  # the owner's local time zone's abbreviation, kept apart so this file holds none
ADR_0005 = "docs/adr/0005-clearance-record-rejected.md"
CONTEXT = ("\n## Context\n\n", "\n\n## Decision\n")  # ADR-0005's Context paragraph lies between
CONTEXT_SHA256 = "65ec680172427f05729ff24701d0da50d085f2808a8b534a8ac4594850cefa33"
NEUTRAL_0005 = (  # Jeff's fixed string, 2026-12-07
    "The plan proposed ADR-0005 as a dated personal clearance record, relayed as the one-way item"
    " H-2 [P3 §11 #14; W1 §5.2]. The decisions log already treats the matter as settled [DEC D-14]."
)
SECURITY = "SECURITY.md"
SECURITY_SHA256 = "b0b2b8734be3b6e01e3f20972c5f07fb059db06879df0e589f4c554955eb2bfb"
FROZEN_NOTE = (
    "The four frozen amendments `prereg/amendments/A-0001` to `A-0004` keep their original local"
    " times: they are hash-locked."
)


class ExportError(Exception):
    """A refusal; the message says which check failed."""


@dataclass(frozen=True)
class Edit:
    """An exact text edit, required to match exactly once."""

    path: str
    old: str
    new: str


@dataclass(frozen=True)
class Owner:
    """The owner's names, derived from the source commit (step 4); never printed."""

    first: str
    surname: str
    user: str


@dataclass(frozen=True)
class Scrub:
    name: str
    pattern: re.Pattern[str]
    replacement: str | Callable[[re.Match[str]], str]


@dataclass(frozen=True)
class Forbidden:
    name: str
    pattern: re.Pattern[bytes]
    allowed_in: tuple[str, ...] = ()
    allowed: Callable[[re.Match[bytes]], bool] | None = None
    text_only: bool = False  # a short pattern: not run over compressed bytes, where it can occur


CI_EDITS = (
    Edit(
        CI,
        "# CI for bindline (plan §1.6). Tool-absent checks are step-level no-ops that print a"
        " notice.\n# The checks share one job, because Actions bills every job by the rounded-up"
        " minute; `scan`\n# stays its own job so its secrets never meet PR-head code. CI runs on"
        " pull requests and on\n# demand, not again on main after a merge: D4 already requires"
        " green ci-ok on the PR's head.\n# ci-ok is the only required check. Changes to this file"
        " are applied by L from a patch.\n",
        "# CI for bindline (plan §1.6), the public export's variant (ADR-0039 step 3). The\n"
        "# private repository's keyed blocked-terms job is left out, since its key is not\n"
        "# shared, and zizmor is not given dependabot.yml, which the export leaves out.\n"
        "# Tool-absent checks are step-level no-ops that print a notice. The checks share one\n"
        "# job, because Actions bills every job by the rounded-up minute. CI runs on pull\n"
        "# requests and on demand; ci-ok is the only required check.\n",
    ),
    Edit(CI, "    needs: [checks, scan]\n", "    needs: [checks]\n"),
    Edit(
        CI,
        "zizmor --offline .github/workflows/ .github/dependabot.yml\n",
        "zizmor --offline .github/workflows/\n",
    ),
)
WORDING = (
    Edit(
        "README.md",
        "Private and pre-release.",
        "Pre-release. This public repository is an export of a private build record;"
        " `PROVENANCE.md` says what that means.",
    ),
    Edit(
        "WRITEUP.md",
        "Status: private and pre-release.",
        "Status: pre-release, published as an export of the private build record"
        " (`PROVENANCE.md`).",
    ),
    Edit(
        "docs/guide/install.md",
        "git clone <the repository's address>\ncd bindline\n",
        "git clone https://github.com/<owner>/<repository>.git\ncd <repository>\n",
    ),
)
PRIVATE = (  # Jeff, 2026-12-07, "Fix and re-export": local times the TIME_SCRUBS do not fit
    Edit(RUNBOOKS[0], f"(Jeff, 2026-10-20 22:07 {LOCAL})", "(Jeff, 2026-10-21 04:07 UTC)"),
    Edit(
        "docs/killlog/hours/wk01/lead-20261020.csv",
        f"PR-07b,11:10 {LOCAL}: G shown",
        "PR-07b,17:10Z: G shown",
    ),
    Edit("docs/killlog/status-wk03.md", f"of 10-31 {LOCAL[0]}ountain time (#51", "of 10-31 (#51"),
)
PUBLIC_SECURITY = """\
# Security policy

## Scope

This public repository is an export of a private build repository (`PROVENANCE.md`). It holds
public or synthetic data only.

## Reporting

Report a vulnerability privately, through GitHub's private vulnerability reporting on this
repository (the Security tab, "Report a vulnerability"), not in a public issue or pull request.
The repository owner reads every report.

## Secrets

This repository holds no secrets. Never commit credentials, keys or tokens. CI runs gitleaks on
every pull request.

## Runbooks

- **Secret leak:** revoke the secret, rotate it, run gitleaks over the full history, and say what
  happened in a commit message.
- **Licence issue:** remove the data concerned and record the removal in a commit message.

No employer data, systems or names, ever.
"""


def scrubs(owner: Owner) -> tuple[Scrub, ...]:
    """The scrubs, in the order they apply, for the owner's names."""
    home = re.escape("/".join(("", "Users", owner.user)))
    names = f"{re.escape(owner.first)}(?: {re.escape(owner.surname)})?"
    return (
        Scrub("the data root", re.compile(rf"{home}/bindline-data(?![\w.-])"), "<your data root>"),
        Scrub("the clone", re.compile(rf"{home}/bindline(?![\w.-])"), "<your clone>"),
        Scrub("other home-folder paths", re.compile(rf"{home}/"), "~/"),
        Scrub(
            "the key-file location",
            re.compile(r"~/\.bindline-key[s]/export\.key"),
            "<your export key file>",
        ),
        Scrub(
            "the tagger lines",
            re.compile(rf"\(tagger {names}, epoch (\d+) [+-]\d{{4}}\)"),
            r"(tagger the repository owner, epoch \1)",
        ),
        *TIME_SCRUBS,
    )


def _utc_first(match: re.Match[str]) -> str:
    """`<date> <local hh:mm> <zone>, <hh:mm> UTC` as `<date> <hh:mm> UTC`, refused unless the UTC
    time is 6 or 7 hours later on the same date, at the same minute, so the date stays right."""
    if int(match[4]) - int(match[2]) not in (6, 7) or match[3] != match[5]:
        raise ExportError(f"a local time {match[0]!r} is not 6 or 7 hours before its UTC time")
    return f"{match[1]} {match[4]}:{match[5]} UTC"


SHIFTED = timezone(timedelta(hours=2))  # the same instant, at an offset that is not the owner's
TIME_SCRUBS = (  # the local time goes and the UTC time stays (Jeff, 2026-12-07)
    Scrub(
        "local times after a UTC time",
        re.compile(
            r"(?:(?<=UTC)|(?<=\dZ)|(?<=UTC on \d{4}-\d\d-\d\d))"
            r" \((?:\d{4}-\d\d-\d\d )?\d\d:\d\d M[T](?: on \d{4}-\d\d-\d\d)?\)"
        ),
        "",
    ),
    Scrub(
        "local times before a UTC time",
        re.compile(r"\b(\d{4}-\d\d-\d\d) (\d\d):(\d\d) M[T], (\d\d):(\d\d) UTC"),
        _utc_first,
    ),
    Scrub(
        "the zone's UTC offset in a timestamp",
        re.compile(r"\b\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d-0[67]:00\b"),
        lambda match: datetime.fromisoformat(match[0]).astimezone(SHIFTED).isoformat(),
    ),
)


EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
RESERVED_DOMAINS = (b"example.com", b"example.net", b"example.org")
RESERVED_TLDS = (b".invalid", b".test", b".example", b".localhost")
FIXTURE_EMAILS = (b"brien@x.org",)  # tests/tools/test_t2_transcript.py: o'brien@x.org


def _email_allowed(match: re.Match[bytes]) -> bool:
    address, domain = match[0].lower(), match[1].lower()
    return (
        address == b"noreply@github.com"
        or domain.endswith(b".noreply.github.com")
        or domain in RESERVED_DOMAINS
        or domain.endswith(RESERVED_TLDS)
        or address in FIXTURE_EMAILS
    )


def _bytes_pattern(text: str) -> re.Pattern[bytes]:
    return re.compile(re.escape(text.encode()), re.IGNORECASE)


def _home_allowed(match: re.Match[bytes]) -> bool:
    return (match[1].lower(), match[2]) in HOME_ALLOWED


TIME_ZONE = re.compile(rb"\b(?:M[T]|M[SD]T|M[o]untain)\b", re.IGNORECASE)
UTC_OFFSET = re.compile(rb"(?:\d\d:\d\d:\d\d(?:\.\d+)?|\s)[+-]0[67]:?00\b")  # not a window's end
KEY_FILE = re.compile(rb"\.bindline-key[s]\b", re.IGNORECASE)


def forbidden(owner: Owner, frozen: Sequence[str] = ()) -> tuple[Forbidden, ...]:
    """The forbidden patterns for the owner's names; the first two are the names themselves. The
    time-zone words are allowed in exactly the `frozen` files (the manifest's), which keep them."""
    return (
        Forbidden("the surname", _bytes_pattern(owner.surname)),
        Forbidden("the home-folder user name", _bytes_pattern(owner.user)),
        Forbidden("a home-folder path", HOME_DIR, allowed=_home_allowed),
        Forbidden(
            "Elon's target placeholder", _bytes_pattern(ELON_PLACEHOLDER), allowed_in=RUNBOOKS
        ),
        Forbidden("an email address", EMAIL, allowed=_email_allowed),
        Forbidden("a local time-zone word", TIME_ZONE, allowed_in=tuple(frozen), text_only=True),
        Forbidden("a local UTC offset", UTC_OFFSET, text_only=True),
        Forbidden("the key-file location", KEY_FILE),
    )


@functools.cache
def _tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        raise ExportError(f"{name} is not on PATH")
    return found


def _env() -> dict[str, str]:
    """The only environment a subprocess gets, built without reading the caller's: PATH to the
    three tools, the C locale, and git with no system or global config and no prompt."""
    dirs = [str(Path(_tool(name)).parent) for name in ("git", "tar", "ssh-keygen")]
    return {
        "PATH": ":".join(dict.fromkeys([*dirs, "/usr/bin", "/bin"])),
        "LC_ALL": "C",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
    }


def _run(argv: Sequence[str], data: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    """The one place a subprocess starts: explicit argv and environment, no shell."""
    return subprocess.run(  # noqa: S603 - fixed tools, arguments built here, minimal environment
        list(argv), env=_env(), input=data, capture_output=True, check=False
    )


def _first(data: bytes) -> str:
    return (data.decode("utf-8", errors="replace").strip().splitlines() or [""])[0]


def _git(repo: Path, *args: str) -> bytes:
    done = _run([_tool("git"), "-C", str(repo), *args])
    if done.returncode != 0:
        raise ExportError(f"git {args[0]} failed (exit {done.returncode}): {_first(done.stderr)}")
    return done.stdout


def _freeze(repo: Path, command: str) -> str:
    """`tools/prereg_freeze.py <command>` on `repo`, in a subprocess; its stdout on exit 0."""
    done = _run([sys.executable, "-I", str(FREEZE), command, "--root", str(repo)])
    out = done.stdout.decode("utf-8", errors="replace")
    if command == "verify" and not out.startswith("prereg: state (c):"):
        detail = _first(done.stdout) or _first(done.stderr)
        raise ExportError(
            f"prereg_freeze verify on the source did not pass in state (c)"
            f" (exit {done.returncode}): {detail}"
        )
    if done.returncode != 0:
        raise ExportError(f"prereg_freeze {command} failed: {_first(done.stderr)}")
    return out


def _check_inputs(repo: Path, commit: str, out: Path) -> tuple[str, str]:
    """Refusals 1 (DIR, a dirty tree, an unknown commit, a missing exclusion); (commit, tree)."""
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ExportError("--out exists and is not an empty folder")
    if out.resolve().is_relative_to(repo.resolve()):
        raise ExportError("--out lies inside the source repository")
    dirty = _git(repo, "status", "--porcelain", "--untracked-files=all").splitlines()
    if dirty:
        raise ExportError(f"the source working tree is dirty ({len(dirty)} paths)")
    done = _run([_tool("git"), "-C", str(repo), "rev-parse", "--verify", "--quiet",
                 "--end-of-options", f"{commit}^{{commit}}"])  # fmt: skip
    if done.returncode != 0:
        raise ExportError(f"unknown commit {commit!r}")
    sha = done.stdout.decode("ascii").strip()
    head = _git(repo, "rev-parse", "--verify", "HEAD").decode("ascii").strip()
    if sha != head:
        raise ExportError(
            f"--commit {commit!r} is {sha}, not HEAD ({head}): the dirty check and the verify"
            " describe HEAD only"
        )
    for rel in EXCLUDED:
        if _run([_tool("git"), "-C", str(repo), "cat-file", "-e", f"{sha}:{rel}"]).returncode:
            raise ExportError(f"the excluded path {rel} is not in commit {sha}")
    return sha, _git(repo, "rev-parse", f"{sha}^{{tree}}").decode("ascii").strip()


def _withheld(repo: Path, sha: str) -> list[tuple[str, str]]:
    """Each withheld file and its SHA-256, which must be the one A-0006 quotes (lines 139-140)."""
    lines = _git(repo, "cat-file", "blob", f"{sha}:{A0006}").decode("utf-8").splitlines()
    found: list[tuple[str, str]] = []
    for rel, number in zip(WITHHELD, A0006_LINES, strict=True):
        quoted = QUOTED.fullmatch(lines[number - 1]) if len(lines) >= number else None
        digest = hashlib.sha256(_git(repo, "cat-file", "blob", f"{sha}:{rel}")).hexdigest()
        if quoted is None or quoted[1] != PurePosixPath(rel).name or quoted[2] != digest:
            raise ExportError(f"{rel}: its SHA-256 is not the one {A0006} line {number} quotes")
        found.append((rel, digest))
    return found


def _owner(repo: Path, sha: str) -> Owner:
    """Step 4: the names from NOTICE's line 2 and the runbooks' home paths, at SHA."""
    notice = _git(repo, "cat-file", "blob", f"{sha}:NOTICE").decode("utf-8").splitlines()
    line = COPYRIGHT.fullmatch(notice[1]) if len(notice) > 1 else None
    if line is None:
        raise ExportError("NOTICE line 2 is not `Copyright <year> <first name> <surname>`")
    users: set[str] = set()
    for rel in RUNBOOKS:
        text = _git(repo, "cat-file", "blob", f"{sha}:{rel}").decode("utf-8")
        users |= set(RUNBOOK_HOME.findall(text))
    if len(users) != 1:
        raise ExportError(f"the runbooks' home paths name {len(users)} user names, not one")
    return Owner(line[1], line[2], users.pop())


def _archive(repo: Path, sha: str, out: Path) -> None:
    """`git archive SHA`, less the exclusions, piped into `tar -x -C DIR`."""
    excludes = [f":(exclude){rel}" for rel in EXCLUDED]
    tar = _git(repo, "archive", "--format=tar", sha, "--", ".", *excludes)
    done = _run([_tool("tar"), "-x", "-f", "-", "-C", str(out)], data=tar)
    if done.returncode != 0:
        raise ExportError(f"tar -x failed (exit {done.returncode}): {_first(done.stderr)}")
    left = [rel for rel in EXCLUDED if (out / rel).exists()]
    if left:
        raise ExportError(f"excluded paths were written: {left}")
    if links := sum(1 for p in out.rglob("*") if p.is_symlink()):
        raise ExportError(f"the commit's tree holds {links} symlinks; the export holds none")


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8") if path.is_file() else ""


def _apply(out: Path, edits: Sequence[Edit]) -> None:
    for edit in edits:
        text = _read(out / edit.path)
        if (count := text.count(edit.old)) != 1:
            raise ExportError(f"{edit.path}: an exact edit matches {count} times, not once:"
                              f" {edit.old.splitlines()[0][:70]!r}")  # fmt: skip
        (out / edit.path).write_bytes(text.replace(edit.old, edit.new).encode("utf-8"))


def _replace_context(out: Path) -> None:
    """Replace ADR-0005's Context paragraph by NEUTRAL_0005. The paragraph is found between its
    heading and the Decision heading, each there exactly once, and must have CONTEXT_SHA256, so
    this file never holds its text and a change to it upstream is noticed."""
    text, (head, tail) = _read(out / ADR_0005), CONTEXT
    if [text.count(head), text.count(tail)] != [1, 1]:
        raise ExportError(f"{ADR_0005}: the Context and Decision headings are not there once each")
    start, end = text.index(head) + len(head), text.index(tail)
    if hashlib.sha256(text[start:end].encode()).hexdigest() != CONTEXT_SHA256:
        raise ExportError(
            f"{ADR_0005}: the Context paragraph is not the text CONTEXT_SHA256 records"
        )
    (out / ADR_0005).write_bytes((text[:start] + NEUTRAL_0005 + text[end:]).encode("utf-8"))


def _replace_security(out: Path) -> None:
    """Replace SECURITY.md, whose private inventory does not ship, by PUBLIC_SECURITY; the source
    must be the text SECURITY_SHA256 records, so a change to it is noticed."""
    if hashlib.sha256((out / SECURITY).read_bytes()).hexdigest() != SECURITY_SHA256:
        raise ExportError(f"{SECURITY}: the source is not the text SECURITY_SHA256 records")
    (out / SECURITY).write_bytes(PUBLIC_SECURITY.encode("utf-8"))


def _cut_scan_job(out: Path) -> None:
    """Remove the keyed `scan` job: the text from its key to `ci-ok`'s, which must be exact."""
    text = _read(out / CI)
    counts = [text.count(SCAN_START), text.count(SCAN_END)]
    start, end = text.find(SCAN_START) + 1, text.find(SCAN_END) + 1
    job = text[start:end]
    if counts != [1, 1] or hashlib.sha256(job.encode()).hexdigest() != SCAN_JOB_SHA256:
        raise ExportError(f"{CI}: the scan job is not the exact text SCAN_JOB_SHA256 records")
    (out / CI).write_bytes((text[:start] + text[end:]).encode("utf-8"))


def ci_problems(text: str) -> list[str]:
    """A structural check of the `ci.yml` variant (no YAML parser in the standard library)."""
    lines = text.splitlines()
    code = [line for line in lines if not line.lstrip().startswith("#")]
    top = [line.split(":", 1)[0] for line in code if line and not line.startswith(" ")]
    after = code[code.index("jobs:") + 1 :] if "jobs:" in code else []
    jobs = [line.strip()[:-1] for line in after if re.fullmatch(r"  [\w-]+:", line)]
    needs = [line.strip() for line in code if line.lstrip().startswith("needs:")]
    problems = [] if top == CI_TOP else [f"top-level keys {top}, not {CI_TOP}"]
    problems += [] if jobs == ["checks", "ci-ok"] else [f"jobs {jobs}, not checks and ci-ok"]
    problems += [] if needs == ["needs: [checks]"] else [f"needs lines {needs}"]
    if "\t" in text or any((len(line) - len(line.lstrip(" "))) % 2 for line in lines):
        problems.append("a tab, or an indentation that is not a multiple of two")
    problems += [f"still names {w!r}" for w in ("secrets.", "dependabot", "scan_blocked_terms")
                 if any(w in line for line in code)]  # fmt: skip
    return problems


def _is_text(data: bytes) -> bool:
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return b"\0" not in data


def _frozen(out: Path) -> list[str]:
    """The frozen files: the paths `prereg/MANIFEST.sha256` lists, if it is there."""
    manifest = out / MANIFEST
    return sorted(parse_manifest(_read(manifest))) if manifest.is_file() else []


def _scrub(out: Path, owner: Owner) -> list[str]:
    """Apply the scrubs to every text file but the frozen ones; the files changed. Refuses if one
    matches nowhere."""
    rules = scrubs(owner)
    hits = {rule.name: 0 for rule in rules}
    changed: list[str] = []
    frozen = {out / rel for rel in _frozen(out)}
    for path in sorted(p for p in out.rglob("*") if p.is_file() and not p.is_symlink()):
        if path in frozen:
            continue
        data = path.read_bytes()
        if not _is_text(data):
            continue
        text = new = data.decode("utf-8")
        for rule in rules:
            new, count = rule.pattern.subn(rule.replacement, new)
            hits[rule.name] += count
        if new != text:
            path.write_bytes(new.encode("utf-8"))
            changed.append(path.relative_to(out).as_posix())
    unmatched = [name for name, count in hits.items() if count == 0]
    if unmatched:
        raise ExportError(f"a scrub pattern matches nowhere: {', '.join(unmatched)}")
    return changed


def _contents(where: str, data: bytes) -> list[tuple[str, bytes]]:
    """What to scan for one file: its bytes and, for a gzip or a zip, the text inside. Any other
    binary, or compressed content that is not text, is refused."""
    if _is_text(data):
        return [(where, data)]
    if data[:2] == GZIP:
        inner = [(f"{where} (decompressed)", gzip.decompress(data))]
    elif data[:4] == ZIP:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            inner = [(f"{where}:{name}", archive.read(name)) for name in archive.namelist()]
    else:
        raise ExportError(f"{where}: a binary file that is neither a gzip nor a zip")
    for name, blob in inner:
        if not _is_text(blob):
            raise ExportError(f"{name}: compressed content that is not text")
    return [(where, data), *inner]


def _hits(rule: Forbidden, blob: bytes) -> int:
    allowed = rule.allowed or (lambda _match: False)
    return sum(1 for match in rule.pattern.finditer(blob) if not allowed(match))


def _mask(text: str, rules: Sequence[Forbidden]) -> str:
    """`text` with the owner's names replaced by their rule names, so no message prints them."""
    data = text.encode("utf-8")
    # the longer name first: a user name that contains the surname is masked whole (#289 m-8)
    for rule in sorted(rules[:2], key=lambda r: len(r.pattern.pattern), reverse=True):
        data = rule.pattern.sub(f"<{rule.name}>".encode(), data)
    return data.decode("utf-8", errors="replace")


def _without_exemption(data: bytes, owner: Owner) -> bytes:
    """The root NOTICE with line 2 blanked while it is exactly the owner's copyright line."""
    lines = data.split(b"\n")
    exempt = rf"Copyright \d{{4}} {re.escape(owner.first)} {re.escape(owner.surname)}\r?"
    if len(lines) > 1 and re.fullmatch(exempt.encode(), lines[1]):
        lines[1] = b""
    return b"\n".join(lines)


def scan(out: Path, owner: Owner) -> list[str]:
    """Each forbidden pattern left in DIR's paths and files, as `<where>: <pattern> (<hits>)`
    with the owner's names masked; ExportError on a symlink or a binary it cannot read."""
    rules = forbidden(owner, _frozen(out))
    found: list[str] = []
    for path in sorted(out.rglob("*")):
        rel = path.relative_to(out).as_posix()
        if path.is_symlink():
            raise ExportError(f"{_mask(rel, rules)}: a symlink")
        found += [
            f"the path {_mask(rel, rules)}: {r.name}" for r in rules if _hits(r, rel.encode())
        ]
        if not path.is_file():
            continue
        data = (
            _without_exemption(path.read_bytes(), owner) if rel == "NOTICE" else path.read_bytes()
        )
        for where, blob in _contents(_mask(rel, rules), data):
            for rule in rules:
                if rule.text_only and not _is_text(blob):
                    continue
                if rel not in rule.allowed_in and (hits := _hits(rule, blob)):
                    found.append(f"{_mask(where, rules)}: {rule.name} ({hits})")
    return found


PROVENANCE_TEMPLATE = """\
# Provenance

This repository is an export of a private repository, which stays the record of provenance.
Each commit on `main` is one export, made by `tools/release/export_public.py` (ADR-0039,
ADR-0041), and this file describes the latest. It also marks the export:
`tools/prereg_freeze.py verify` runs in provenance mode, and tests marked `history` skip.

## Export

- Private export commit: `{sha}`
- Its tree: `{tree}`
- SHA-256 of `prereg/MANIFEST.sha256`: `{manifest}`

{section}
## What provenance mode does not check

Provenance mode checks `prereg/MANIFEST.sha256` against the files here, and each recorded tag's
line count and prefix digest against that manifest. It does not check the tag names, tag object
ids or commit ids above, which name objects in the private repository only. Nor does it check the
tag signatures, or the order of events: that each tag came after the files it froze and before
the runs it governs. Those checks run only in the private repository.

## Withheld files

Two T2 capture receipts are withheld: they name the owner's private plugins and connectors. Their
SHA-256, as A-0006 quotes them (`{a0006}`, lines 139-140):

{withheld}
`tools/t2/capture.py` counts its launches from the capture receipts in `data-manifests/t2/cli/`,
so here its launch count is short by the launches those two receipts record.

## Excluded files

The withheld files, and files that work only in the private repository:

{excluded}
## Changed files

By name only; no private hash is given.

- `{ci}`, a variant: the keyed `scan` job removed, `ci-ok`'s `needs`
  without it, zizmor not given `.github/dependabot.yml`, and the header comment updated.
- Private-repository wording rewritten: {rewritten}.
- `{security}`, replaced by a public version without the private secrets inventory.
- Scrubbed (the owner's surname, home-folder paths, the key-file location, the tagger lines' names
  and UTC offsets, local times, and ADR-0005's Context paragraph):
{scrubbed}- {frozen_note}

## Statements

- Commit ids, PR numbers and Actions run URLs in the records refer to the private repository.
- Freeze-before-run ordering and the tag signatures can be checked only there.
- No scored run can be repeated from the public repository: `require_frozen`
  (`src/bindline/prereg/guard.py`) refuses without the tags, so T1, T3, T4 (its machine step
  included) and T6 do not run here.
- Process records (`CONTRIBUTING.md`, `docs/roadmap.md`, `docs/video-script.md`, the ADRs) keep
  their wording, but for the changes above, and describe the private build.
- If the private repository is ever deleted, the records' citations lose their referent.
"""


def provenance(ids: tuple[str, str], section: str, manifest: str,
               withheld: Sequence[tuple[str, str]], scrubbed: Sequence[str]) -> str:  # fmt: skip
    """PROVENANCE.md (ADR-0039 step 5); `ids` is the export commit and its tree."""
    return PROVENANCE_TEMPLATE.format(
        sha=ids[0],
        tree=ids[1],
        manifest=manifest,
        section=section,
        a0006=A0006,
        withheld="".join(f"- `{rel}` `{digest}`\n" for rel, digest in withheld),
        excluded="".join(f"- `{rel}{'/' if rel in FOLDERS else ''}`\n" for rel in EXCLUDED),
        ci=CI,
        rewritten=", ".join(f"`{rel}`" for rel in sorted({edit.path for edit in WORDING})),
        scrubbed="".join(f"  - `{rel}`\n" for rel in scrubbed),
        security=SECURITY,
        frozen_note=FROZEN_NOTE,
    )


@dataclass(frozen=True)
class Report:
    commit: str
    files: int
    size: int
    scrubbed: list[str]


def _build(repo: Path, sha: str, tree: str, out: Path) -> Report:
    _freeze(repo, "verify")
    section = _freeze(repo, "tags")
    pf.parse_tag_section(section)
    withheld = _withheld(repo, sha)
    owner = _owner(repo, sha)
    _archive(repo, sha, out)
    _cut_scan_job(out)
    _apply(out, [*CI_EDITS, *WORDING, *PRIVATE])
    _replace_context(out)
    _replace_security(out)
    if problems := ci_problems(_read(out / CI)):
        raise ExportError(f"{CI}: the variant fails the structural check: {problems}")
    scrubbed = sorted({*_scrub(out, owner), ADR_0005, *(edit.path for edit in PRIVATE)})
    manifest = hashlib.sha256((out / "prereg/MANIFEST.sha256").read_bytes()).hexdigest()
    text = provenance((sha, tree), section, manifest, withheld, scrubbed)
    (out / pf.PROVENANCE).write_bytes(text.encode("utf-8"))
    if left := scan(out, owner):
        raise ExportError(f"forbidden patterns are left after scrubbing: {'; '.join(left)}")
    if problems := pf.provenance_problems(out):
        raise ExportError(f"provenance mode fails on the export: {'; '.join(problems)}")
    files = [p for p in out.rglob("*") if p.is_file()]
    return Report(sha, len(files), sum(p.stat().st_size for p in files), scrubbed)


def export(repo: Path, commit: str, out: Path) -> Report:
    """Write the public tree of `commit` into `out`; ExportError (and `out` as found) if refused."""
    sha, tree = _check_inputs(repo, commit, out)
    created = not out.exists()
    out.mkdir(exist_ok=True)
    try:
        return _build(repo, sha, tree, out)
    except BaseException:
        if created:
            shutil.rmtree(out)
        else:
            for child in out.iterdir():
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink()
        raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="export_public", description=DESCRIPTION)
    parser.add_argument("--commit", required=True, help="the private commit to export")
    parser.add_argument("--out", type=Path, required=True, help="a new or empty folder")
    parser.add_argument("--repo", type=Path, default=REPO, help="the source repository")
    ns = parser.parse_args(argv)
    try:
        report = export(ns.repo, ns.commit, ns.out.absolute())
    except (ExportError, PreregError, OSError, ValueError, EOFError, zipfile.BadZipFile,
            zlib.error) as exc:  # fmt: skip
        print(f"export_public: refused: {exc}", file=sys.stderr)
        return 2
    print(f"export_public: wrote {report.files} files ({report.size} bytes) from {report.commit}")
    print(f"export_public: excluded {len(EXCLUDED)} paths; scrubbed {len(report.scrubbed)} files:")
    print("".join(f"  {rel}\n" for rel in report.scrubbed), end="")
    print(f"export_public: {CI} variant passed the structural check (no stdlib YAML parser)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
