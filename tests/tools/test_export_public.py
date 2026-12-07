"""Tests for tools/release/export_public.py (ADR-0039 steps 2 to 5), IDs X-01..X-04; not
pre-registered.

The source is a throwaway repository built with prereg_repo.py: the scope frozen under two
SSH-signed tags, an A-0006 that quotes the two withheld capture files on lines 139-140, every
excluded path, this repository's own `ci.yml`, four public-facing files and ADR-0005, and planted
personal text the scrubs must remove: local times, written with ep.LOCAL so that this file
holds none, and the export key file's folder. Its owner is made up (FIRST, SURNAME, USER), and
the tool must find those names as it finds the real ones: from NOTICE's line 2 and the runbooks'
home paths. This file holds no real name. X-04 exports this repository's HEAD from a local clone.

None of these tests runs the local loop inside an export: the loop runs this suite, so it would
recurse, and it takes minutes. ADR-0039 step 6 runs the loop in the dry run's exported repository.
Every test is marked `history`, so the exported suite skips them.
"""

import bz2
import gzip
import hashlib
import io
import shutil
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]  # PyYAML, a dev dependency through pre-commit
from prereg_repo import commit, freeze, git, keypair, make_repo, tag, write
from tools.release import export_public as ep

from tools import prereg_freeze as pf

pytestmark = pytest.mark.history

FIRST, SURNAME, USER = "Ada", "Brackwater", "adaquill"  # made up; the user name is distinct
OWNER = f"{FIRST} {SURNAME}"
HOME = "/".join(("", "Users", USER))
NOTICE = f"bindline\nCopyright 2026 {OWNER}\n"
CAPTURES = {ep.WITHHELD[0]: '{"calls": ["first"]}\n', ep.WITHHELD[1]: '{"calls": ["second"]}\n'}
COPIED = (ep.CI, "README.md", "WRITEUP.md", ep.SECURITY, "docs/guide/install.md", ep.ADR_0005)
ADR = "docs/adr/0010-frozen.md"
LOCAL, ZONE_NAME = ep.LOCAL, ep.LOCAL[0] + "ountain"  # kept apart, as ep.LOCAL is
OFFSET, KEYS = "-0" + "6", ".bindline-" + "keys"  # the zone's offset; the key file's folder
TAGGER = f"tag time 2026-10-20T19:05:39Z (tagger {{}}, epoch 1792523139 {OFFSET}00); pushed\n"
RUNBOOK = (
    f"Paths assume the clone at `{HOME}/bindline` and the data root at `{HOME}/bindline-data`.\n"
    f"cat {HOME}/{KEYS}/export.key\nrsync -av {HOME}/x/ {ep.ELON_PLACEHOLDER}/x/\n"
    f"cd {HOME}/bindline-old/sub\n"  # not the clone: the lookahead leaves it to the home rule
    f"No names (Jeff, 2026-10-20 22:07 {LOCAL}).\n"  # a PRIVATE exact edit
)
ROADMAP = "docs/roadmap.md"
TIMES = (  # each TIME_SCRUBS form, and the line it becomes
    (f"D5, 2026-10-21 03:01 UTC (2026-10-20 21:01 {LOCAL}): a\n", "D5, 2026-10-21 03:01 UTC: a\n"),
    (f"Y 14:12Z (08:12 {LOCAL}): b\n", "Y 14:12Z: b\n"),
    (
        f"at 01:44 UTC on 2026-10-22 (19:44 {LOCAL} on 2026-10-21): c\n",
        "at 01:44 UTC on 2026-10-22: c\n",
    ),
    (f"(Jeff, 2026-10-22 08:12 {LOCAL}, 14:12 UTC)\n", "(Jeff, 2026-10-22 14:12 UTC)\n"),
    (f"at 2026-10-22T12:00:00{OFFSET}:00.\n", "at 2026-10-22T20:00:00+02:00.\n"),
)
LEAD_CSV, WK03 = ep.PRIVATE[1].path, ep.PRIVATE[2].path
PLANTED = {  # the PRIVATE exact edits' targets, and what each becomes
    LEAD_CSV: (f"x,PR-07b,11:10 {LOCAL}: G shown one\n", "x,PR-07b,17:10Z: G shown one\n"),
    WK03: (f"evening of 10-31 {ZONE_NAME} time (#51 to #67)\n", "evening of 10-31 (#51 to #67)\n"),
}
NEUTRAL_0005 = (  # Jeff's fixed string, 2026-12-07
    "The plan proposed ADR-0005 as a dated personal clearance record, relayed as the one-way item"
    " H-2 [P3 §11 #14; W1 §5.2]. The decisions log already treats the matter as settled [DEC D-14]."
)
FROZEN_TIME = f"decided 04:07 UTC (2026-10-20 22:07 {LOCAL})\n"  # in the frozen A-0006: kept
GZ = "data-manifests/t4/run.log.gz"
AT = "@"  # kept apart so that this file holds no address

Run = Callable[..., tuple[int, str, str]]


def _a0006() -> str:
    """138 filler lines, then the two quoted capture lines (139-140), as A-0006 has them."""
    lines = [f"line {n}\n" for n in range(1, 139)]
    lines[4] = FROZEN_TIME
    for rel, text in CAPTURES.items():
        digest = hashlib.sha256(text.encode()).hexdigest()
        lines.append(f"    - `{Path(rel).name}`, `{digest}`;\n")
    return "".join(lines) + "- **T5: none.**\n"


def _zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("source")
    key = keypair(root, "operator")
    repo = make_repo(root, signer=key)
    freeze(repo)
    tag(repo, "prereg-v1", key, when=1)
    private = {rel: "private\n" for rel in ep.EXCLUDED if rel not in {*CAPTURES, *ep.FOLDERS}}
    write(repo, {rel: (ep.REPO / rel).read_text(encoding="utf-8") for rel in COPIED})
    write(repo, {**private, ".claude/settings.json": "{}\n", **CAPTURES, ep.A0006: _a0006()})
    write(repo, {"NOTICE": NOTICE, ADR: TAGGER.format(OWNER), ep.RUNBOOKS[0]: RUNBOOK})
    write(repo, {ep.RUNBOOKS[1]: f"builtin cd {HOME}/bindline\n"})
    write(repo, {ROADMAP: "".join(old for old, _new in TIMES)})
    write(repo, {rel: old for rel, (old, _new) in PLANTED.items()})
    write(repo, {"tests/fixture.py": '"/Users/someone"  # someone@example.invalid\n'})
    write(repo, {GZ: "", "templates/plan.xlsx": ""})
    log = b"a clean log in " + b"/".join([b"", b"home", b"runner", b"work"]) + b"\n"
    (repo / GZ).write_bytes(gzip.compress(log))
    (repo / "templates/plan.xlsx").write_bytes(_zip({"sheet.xml": b"<sheet/>"}))
    assert pf.main(["amend", ep.A0006, "--root", str(repo)]) == 0
    commit(repo, "the rest")
    tag(repo, "prereg-v1-a1", key, when=2)
    return repo


@pytest.fixture
def source(built: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(built, tmp_path / "repo", symlinks=True))


@pytest.fixture
def run(capsys: pytest.CaptureFixture[str]) -> Run:
    def _run(repo: Path, out: Path, sha: str = "HEAD") -> tuple[int, str, str]:
        capsys.readouterr()
        code = ep.main(["--repo", str(repo), "--commit", sha, "--out", str(out)])
        stdout, stderr = capsys.readouterr()
        return code, stdout, stderr

    return _run


def _verifies_as_a_one_commit_repository(out: Path, capsys: pytest.CaptureFixture[str]) -> None:
    git(out, "init", "-q")
    commit(out, "export")
    assert pf.main(["verify", "--root", str(out)]) == 0
    assert "prereg: provenance mode:" in capsys.readouterr().out


def test_x01_the_export_excludes_scrubs_rewrites_and_verifies(
    run: Run, source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sha = git(source, "rev-parse", "HEAD").strip()
    assert ep._owner(source, sha) == ep.Owner(FIRST, SURNAME, USER)
    out = tmp_path / "public"
    code, stdout, stderr = run(source, out)
    assert (code, stderr) == (0, "")
    changed = sorted([ADR, *ep.RUNBOOKS, ROADMAP, ep.ADR_0005, *PLANTED])
    assert f"scrubbed 7 files:\n{''.join(f'  {rel}\n' for rel in changed)}" in stdout
    assert SURNAME not in stdout + stderr
    assert git(source, "status", "--porcelain", "--untracked-files=all") == ""
    assert [rel for rel in ep.EXCLUDED if (out / rel).exists()] == []
    assert (out / ".github/allowed_signers").is_file()
    assert (out / "NOTICE").read_text(encoding="utf-8") == NOTICE  # the one exemption
    assert (out / ADR).read_text(encoding="utf-8") == (
        "tag time 2026-10-20T19:05:39Z (tagger the repository owner, epoch 1792523139); pushed\n"
    )
    assert (out / ep.RUNBOOKS[0]).read_text(encoding="utf-8") == (
        "Paths assume the clone at `<your clone>` and the data root at `<your data root>`.\n"
        f"cat <your export key file>\nrsync -av ~/x/ {ep.ELON_PLACEHOLDER}/x/\n"
        "cd ~/bindline-old/sub\nNo names (Jeff, 2026-10-21 04:07 UTC).\n"
    )
    assert (out / ROADMAP).read_text(encoding="utf-8") == "".join(new for _old, new in TIMES)
    for rel, (_old, new) in PLANTED.items():
        assert (out / rel).read_text(encoding="utf-8") == new
    frozen = (out / ep.A0006).read_bytes()
    assert frozen == (source / ep.A0006).read_bytes()
    assert FROZEN_TIME.encode() in frozen  # exempt: the frozen file keeps its local time
    adr_0005 = (out / ep.ADR_0005).read_text(encoding="utf-8")
    before, rest = _read(source, ep.ADR_0005).split("\n## Context\n\n")
    after = rest.split("\n\n## Decision\n")[1]
    assert adr_0005 == f"{before}\n## Context\n\n{NEUTRAL_0005}\n\n## Decision\n{after}"
    assert adr_0005.count(f"\n{NEUTRAL_0005}\n") == 1
    assert "\n## Decision\n\nJeff decided on 2026-10-18 not to keep" in adr_0005
    security = (out / ep.SECURITY).read_text(encoding="utf-8")
    assert security == ep.PUBLIC_SECURITY
    assert security.endswith("\nNo employer data, systems or names, ever.\n")
    assert "inventory" not in security
    assert "private vulnerability reporting" in security
    for edit in ep.WORDING:
        text = (out / edit.path).read_text(encoding="utf-8")
        assert (edit.old in text, edit.new in text) == (False, True)
    ci = (out / ep.CI).read_text(encoding="utf-8")
    assert ep.ci_problems(ci) == []
    parsed = yaml.safe_load(ci)  # a YAML parser, which the tool itself has none of
    assert list(parsed["jobs"]) == ["checks", "ci-ok"]
    assert parsed["jobs"]["ci-ok"]["needs"] == ["checks"]
    assert "zizmor --offline .github/workflows/\n" in ci
    assert "secrets." not in ci
    assert ".github/dependabot.yml" not in ci
    marker = (out / pf.PROVENANCE).read_text(encoding="utf-8")
    assert [r.tag for r in pf.parse_tag_section(marker)] == ["prereg-v1", "prereg-v1-a1"]
    assert f"- Private export commit: `{sha}`" in marker
    assert f"- Its tree: `{git(source, 'rev-parse', 'HEAD^{tree}').strip()}`" in marker
    manifest = hashlib.sha256((out / "prereg/MANIFEST.sha256").read_bytes()).hexdigest()
    assert f"- SHA-256 of `prereg/MANIFEST.sha256`: `{manifest}`" in marker
    for rel, body in CAPTURES.items():
        assert f"- `{rel}` `{hashlib.sha256(body.encode()).hexdigest()}`\n" in marker
    for line in (
        "## What provenance mode does not check",
        "- `.claude/`",
        f"  - `{ADR}`",
        f"- {ep.FROZEN_NOTE}\n",
        "- `SECURITY.md`, replaced by a public version",
    ):
        assert line in marker
    assert ep.scan(out, ep.Owner(FIRST, SURNAME, USER)) == []
    _verifies_as_a_one_commit_repository(out, capsys)


def _plant(source: Path, files: dict[str, str | bytes]) -> None:
    for rel, data in files.items():
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        raw = data.encode() if isinstance(data, str) else data
        (source / rel).write_bytes(raw)
    commit(source, "plant")


def _refused(run: Run, source: Path, out: Path, message: str, sha: str = "HEAD") -> None:
    code, stdout, stderr = run(source, out, sha)
    assert (code, stdout) == (2, "")
    assert stderr.startswith("export_public: refused: ")
    assert "Traceback" not in stderr
    assert message in stderr
    assert SURNAME.lower() not in stderr.lower()
    assert USER not in stderr


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("dirty", "the source working tree is dirty (1 paths)"),
        ("unknown-commit", "unknown commit '0000000000000000000000000000000000000000'"),
        ("not-head", "not HEAD"),
        ("out-not-empty", "exists and is not an empty folder"),
        ("out-inside-source", "lies inside the source repository"),
        ("verify-fails", "prereg_freeze verify on the source did not pass in state (c) (exit 1)"),
        ("missing-exclusion", "the excluded path CLAUDE.md is not in commit"),
        ("withheld-hash", f"{ep.WITHHELD[0]}: its SHA-256 is not the one {ep.A0006} line 139"),
    ],
)
def test_x02_each_input_refusal_exits_2_and_writes_nothing(
    run: Run, source: Path, tmp_path: Path, case: str, message: str
) -> None:
    out, sha = tmp_path / "public", "HEAD"
    if case == "dirty":
        write(source, {"stray.txt": "x\n"})
    elif case in {"unknown-commit", "not-head"}:
        sha = "0" * 40 if case == "unknown-commit" else "HEAD~1"
    elif case == "out-not-empty":
        write(out, {"keep.txt": "x\n"})
    elif case == "out-inside-source":
        out = source / "public"
    elif case == "verify-fails":
        _plant(source, {"prereg/T2-test-2.md": "# T2 edited after the freeze\n"})
    elif case == "missing-exclusion":
        git(source, "rm", "-q", "CLAUDE.md")
        commit(source, "drop")
    else:
        _plant(source, {ep.WITHHELD[0]: "{}\n"})
    _refused(run, source, out, message, sha)
    assert sorted(out.glob("*")) == ([out / "keep.txt"] if case == "out-not-empty" else [])


def _ci_text(source: Path, rel: str, old: str) -> dict[str, str | bytes]:
    return {rel: (source / rel).read_text(encoding="utf-8").replace(old, old.upper(), 1)}


def _read(source: Path, rel: str) -> str:
    return (source / rel).read_text(encoding="utf-8")


def _home(root: str, folder: str) -> str:
    return "/".join(("", root, folder, "x")) + "\n"


PLANTS: dict[str, Callable[[Path], dict[str, str | bytes]]] = {
    "ci-header": lambda s: _ci_text(s, ep.CI, "# CI for"),
    "ci-scan-job": lambda s: _ci_text(s, ep.CI, "timeout-minutes: 10"),
    "wording": lambda s: _ci_text(s, "README.md", "Private and pre-release."),
    "security-hash": lambda s: {ep.SECURITY: _read(s, ep.SECURITY) + "\n"},
    "adr-0005": lambda s: {ep.ADR_0005: _read(s, ep.ADR_0005).replace("The plan", "The  plan")},
    "adr-0005-heading": lambda s: {ep.ADR_0005: _read(s, ep.ADR_0005) + "\n## Decision\n"},
    "local-time-left": lambda _s: {"docs/x.md": f"at 11:10 {LOCAL} today\n"},
    "zone-name-left": lambda _s: {"docs/x.md": f"in {ZONE_NAME.lower()} time\n"},
    "unfrozen-prereg": lambda _s: {"prereg/notes.md": f"kept 22:07 {LOCAL}\n"},
    "offset-left": lambda _s: {"docs/x.md": f"epoch 1 {OFFSET}00\n"},
    "wrong-offset": lambda _s: {"docs/x.md": f"2026-10-22 08:12 {LOCAL}, 23:12 UTC\n"},
    "wrong-minute": lambda _s: {"docs/x.md": f"2026-10-22 08:12 {LOCAL}, 14:13 UTC\n"},
    "gz-local-time": lambda _s: {GZ: gzip.compress(f"at 11:10 {LOCAL} today\n".encode())},
    "key-file-left": lambda _s: {"docs/x.md": f"see {KEYS}/other.key\n"},
    "notice-line-2": lambda _s: {"NOTICE": f"bindline\n\nCopyright 2026 {OWNER}\n"},
    "two-users": lambda _s: {ep.RUNBOOKS[1]: f"cd {HOME}/a\ncd {_home('Users', 'bo')}"},
    "no-scrub-match": lambda _s: {ADR: "no tagger line\n"},
    "surname-left": lambda _s: {"docs/x.md": f"Written by {OWNER}.\n"},
    "upper-case": lambda _s: {"docs/x.md": f"BY {SURNAME.upper()}\n"},
    "bare-user": lambda _s: {"docs/x.md": f"login {USER}\n"},
    "second-notice-line": lambda _s: {"NOTICE": NOTICE + f"Copyright 2026 {OWNER}\n"},
    "notice-elsewhere": lambda _s: {"docs/NOTICE": NOTICE},
    "path-name": lambda _s: {f"docs/notes-{SURNAME.lower()}.md": "clean\n"},
    "gz": lambda _s: {GZ: gzip.compress(f"by {OWNER}\n".encode())},
    "zip-member": lambda _s: {"templates/plan.xlsx": _zip({"sheet.xml": OWNER.encode()})},
    "gz-in-zip": lambda _s: {"templates/plan.xlsx": _zip({"inner.gz": gzip.compress(b"x")})},
    "utf-16": lambda _s: {"docs/u.txt": "plain words".encode("utf-16")},
    "bz2": lambda _s: {"docs/a.bz2": bz2.compress(b"plain words")},
    "corrupt-gz": lambda _s: {GZ: gzip.compress(b"plain words")[:10] + b"\x07" + bytes(20)},
    "corrupt-zip": lambda _s: {"templates/plan.xlsx": b"PK\x03\x04" + b"\xff" * 40},
    "placeholder": lambda _s: {"docs/x.md": f"rsync x {ep.ELON_PLACEHOLDER}/x\n"},
    "email": lambda _s: {"docs/x.md": f"mail dev{AT}contoso.com, noreply{AT}github.com\n"},
    "hyphenated-home": lambda _s: {"docs/x.md": _home("Users", "someone-real")},
    "home-folder": lambda _s: {"docs/x.md": _home("home", "ada")},
    "swapped-users-runner": lambda _s: {"docs/x.md": _home("Users", "runner")},
    "swapped-home-someone": lambda _s: {"docs/x.md": _home("home", "someone")},
}
LEFT = "forbidden patterns are left after scrubbing: "


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("ci-header", ".github/workflows/ci.yml: an exact edit matches 0 times, not once"),
        ("ci-scan-job", "the scan job is not the exact text SCAN_JOB_SHA256 records"),
        ("wording", "README.md: an exact edit matches 0 times, not once"),
        ("security-hash", "SECURITY.md: the source is not the text SECURITY_SHA256 records"),
        ("adr-0005", f"{ep.ADR_0005}: the Context paragraph is not the text CONTEXT_SHA256"),
        ("adr-0005-heading", f"{ep.ADR_0005}: the Context and Decision headings are not there"),
        ("local-time-left", f"{LEFT}docs/x.md: a local time-zone word (1)"),
        ("zone-name-left", f"{LEFT}docs/x.md: a local time-zone word (1)"),
        ("unfrozen-prereg", f"{LEFT}prereg/notes.md: a local time-zone word (1)"),
        ("offset-left", f"{LEFT}docs/x.md: a local UTC offset (1)"),
        ("wrong-offset", "is not 6 or 7 hours before its UTC time"),
        ("wrong-minute", "is not 6 or 7 hours before its UTC time"),
        ("gz-local-time", f"{LEFT}{GZ} (decompressed): a local time-zone word (1)"),
        ("key-file-left", f"{LEFT}docs/x.md: the key-file location (1)"),
        ("notice-line-2", "NOTICE line 2 is not `Copyright <year> <first name> <surname>`"),
        ("two-users", "the runbooks' home paths name 2 user names, not one"),
        ("no-scrub-match", "a scrub pattern matches nowhere: the tagger lines"),
        ("surname-left", f"{LEFT}docs/x.md: the surname (1)"),
        ("upper-case", f"{LEFT}docs/x.md: the surname (1)"),
        ("bare-user", f"{LEFT}docs/x.md: the home-folder user name (1)"),
        ("second-notice-line", f"{LEFT}NOTICE: the surname (1)"),
        ("notice-elsewhere", f"{LEFT}docs/NOTICE: the surname (1)"),
        ("path-name", f"{LEFT}the path docs/notes-<the surname>.md: the surname"),
        ("gz", f"{LEFT}{GZ} (decompressed): the surname (1)"),
        ("zip-member", f"{LEFT}templates/plan.xlsx:sheet.xml: the surname (1)"),
        ("gz-in-zip", "templates/plan.xlsx:inner.gz: compressed content that is not text"),
        ("utf-16", "docs/u.txt: a binary file that is neither a gzip nor a zip"),
        ("bz2", "docs/a.bz2: a binary file that is neither a gzip nor a zip"),
        ("corrupt-gz", "refused: Error -3 while decompressing data: invalid block type"),
        ("corrupt-zip", "refused: File is not a zip file"),
        ("placeholder", f"{LEFT}docs/x.md: Elon's target placeholder (1)"),
        ("email", f"{LEFT}docs/x.md: an email address (1)"),
        ("hyphenated-home", f"{LEFT}docs/x.md: a home-folder path (1)"),
        ("home-folder", f"{LEFT}docs/x.md: a home-folder path (1)"),
        ("swapped-users-runner", f"{LEFT}docs/x.md: a home-folder path (1)"),
        ("swapped-home-someone", f"{LEFT}docs/x.md: a home-folder path (1)"),
        ("symlink", "the commit's tree holds 1 symlinks; the export holds none"),
    ],
)
def test_x02b_each_content_refusal_exits_2_and_leaves_out_as_found(
    run: Run, source: Path, tmp_path: Path, case: str, message: str
) -> None:
    """Refused after DIR was made: an absent --out is removed again, an empty one left empty."""
    out = tmp_path / "public"
    if case == "symlink":
        (source / "docs").mkdir(exist_ok=True)
        (source / "docs/link").symlink_to(_home("Users", USER).strip())
        commit(source, "a symlink into the owner's home folder")
    else:
        _plant(source, PLANTS[case](source))
    if case == "gz":
        out.mkdir()
    _refused(run, source, out, message)
    assert (out.exists(), sorted(out.glob("*"))) == (case == "gz", [])


def test_x02c_a_malformed_tag_block_is_a_refusal_not_a_traceback(
    run: Run, source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = ep._freeze

    def freeze_tags_broken(repo: Path, command: str) -> str:
        return real(repo, command) if command == "verify" else "## Pre-registration tags\n"

    monkeypatch.setattr(ep, "_freeze", freeze_tags_broken)
    _refused(run, source, tmp_path / "public", "the tag block is not a closed ```text fence")
    assert not (tmp_path / "public").exists()


def test_x03_the_structural_check_finds_a_broken_variant() -> None:
    ci = (ep.REPO / ep.CI).read_text(encoding="utf-8")
    assert ep.ci_problems(ci) == [
        "jobs ['checks', 'scan', 'ci-ok'], not checks and ci-ok",
        "needs lines ['needs: [checks, scan]']",
        "still names 'secrets.'",
        "still names 'dependabot'",
        "still names 'scan_blocked_terms'",
    ]
    assert ep.ci_problems("jobs:\n   odd:\n  \tx\n") == [
        "top-level keys ['jobs'], not ['name', 'on', 'permissions', 'concurrency', 'defaults',"
        " 'jobs']",
        "jobs [], not checks and ci-ok",
        "needs lines []",
        "a tab, or an indentation that is not a multiple of two",
    ]


def test_x04_this_repository_exports_and_verifies_in_provenance_mode(
    run: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The real export of HEAD, from a local clone so the working tree is clean (about 2 s)."""
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(ep.REPO), str(clone))
    git(clone, "checkout", "-q", "--detach", git(ep.REPO, "rev-parse", "HEAD").strip())
    out = tmp_path / "public"
    code, stdout, stderr = run(clone, out)
    assert (code, stderr) == (0, "")
    assert "scrubbed 24 files:\n" in stdout
    assert f"  {ep.ADR_0005}\n  docs/adr/0010" in stdout
    assert [rel for rel in ep.EXCLUDED if (out / rel).exists()] == []
    assert len(pf.parse_tag_section((out / pf.PROVENANCE).read_text(encoding="utf-8"))) >= 7
    _verifies_as_a_one_commit_repository(out, capsys)


def test_x02d_a_user_name_that_contains_the_surname_is_masked_whole() -> None:
    """#289 m-8: the longer name is masked first, so no part of the user name is printed."""
    owner = ep.Owner(first=FIRST, surname=SURNAME, user=f"ada{SURNAME.lower()}")
    masked = ep._mask(f"docs/notes-ada{SURNAME.lower()}.md", ep.forbidden(owner))
    assert masked == "docs/notes-<the home-folder user name>.md"
