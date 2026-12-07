"""Pre-registration freeze tool (plan §2.4, §2.6): manifest, amend, tags and the three-state verify.

`manifest` writes prereg/MANIFEST.sha256 in sha256sum format (LF-normalized bytes, paths sorted)
for the frozen scope: prereg/COMMON.md, prereg/T1-*.md to T7-*.md, docs/adr/0009-*.md and
vocab/task_class.yaml. `amend PATH` appends one line for a new prereg/amendments/A-NNNN-<slug>.md
and leaves the base lines untouched. `verify` (the CI `prereg` job) has three states: (a) no
manifest and no prereg-* tag passes with a notice; (b) with a manifest and no tag, every line must
match its file and every scope file must be listed; (c) with prereg-* tags, (b) holds, every tag
verifies against .github/allowed_signers, and every file a tag lists is unchanged since the newest
tag that lists it. State (b) fails when the manifest lists an amendment: that is a clone without
its tags, since an amendment is only listed after a tag (ADR-0039 step 1).

Provenance mode (ADR-0039): `PROVENANCE.md` at the repository root marks a public export, which
carries no history and no tags. Only the export tool writes it. With the marker and no prereg-*
tag, verify checks the manifest against the files, as in (b), and each tag recorded in the
marker's "## Pre-registration tags" block against the manifest: the recorded line count and the
SHA-256 of that many leading manifest lines must match, the line counts must not decrease from one
record to the next, and the last recorded tag must cover every manifest line. Tag signatures and
freeze-before-run order cannot be checked there, and verify says so. The marker together with any
prereg-* tag fails closed. `provenance_problems` runs the same checks with no git call, for the
export tool's own output (tools/release/export_public.py).

`render_tag_section` (the `tags` command prints it) writes that block from a repository's tags:
one line per tag, oldest first, inside a ```text fence, each of the form (one line, wrapped here)
    <tag> object=<tag object id> commit=<target commit>
        manifest_lines=<n> manifest_prefix_sha256=<64 hex digits>
Exit 0 pass, 1 verify failure, 2 fail closed.
"""

import argparse
import hashlib
import itertools
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bindline.prereg.manifest import (
    MANIFEST,
    SIGNERS,
    PreregError,
    git,
    manifest_at,
    parse_manifest,
    prereg_tags,
    sha256_lf,
    show,
    tag_verifies,
)

REPO = Path(__file__).resolve().parents[1]
DESCRIPTION = "Pre-registration manifest, amend and verify: exit 0 pass, 1 fail, 2 fail closed."
SCOPE = [
    "prereg/COMMON.md",
    *[f"prereg/T{n}-*.md" for n in range(1, 8)],
    "docs/adr/0009-*.md",
    "vocab/task_class.yaml",
]
AMENDMENT = re.compile(r"prereg/amendments/A-\d{4}-[a-z0-9-]+\.md")
PROVENANCE = "PROVENANCE.md"
TAG_HEADING = "## Pre-registration tags"
OBJECT_ID = r"[0-9a-f]{40}(?:[0-9a-f]{24})?"  # SHA-1, or the SHA-256 object format
TAG_RECORD = re.compile(
    rf"(prereg-[A-Za-z0-9._-]+) object=({OBJECT_ID}) commit=({OBJECT_ID})"
    r" manifest_lines=([1-9][0-9]*) manifest_prefix_sha256=([0-9a-f]{64})"
)
PRIVATE_ONLY = (
    "prereg: provenance mode: tag signatures and freeze-before-run order can be checked only in"
    " the private record (PROVENANCE.md)"
)


@dataclass(frozen=True)
class TagRecord:
    """One line of the PROVENANCE.md tag block."""

    tag: str
    object: str
    commit: str
    manifest_lines: int
    manifest_prefix_sha256: str

    def line(self) -> str:
        return (
            f"{self.tag} object={self.object} commit={self.commit}"
            f" manifest_lines={self.manifest_lines}"
            f" manifest_prefix_sha256={self.manifest_prefix_sha256}"
        )


def scope_files(root: Path) -> list[str]:
    files: list[str] = []
    for pattern in SCOPE:
        found = [p.relative_to(root).as_posix() for p in root.glob(pattern)]
        if len(found) != 1:
            raise PreregError(f"{pattern}: expected one file, found {len(found)}")
        files += found
    return sorted(files)


def _hash(root: Path, rel: str) -> str | None:
    path = root / rel
    return sha256_lf(path.read_bytes()) if path.is_file() else None


def _prefix_digest(manifest_bytes: bytes, lines: int) -> str | None:
    """SHA-256 of the first `lines` LF-normalized lines, or None if there are fewer."""
    kept = manifest_bytes.replace(b"\r\n", b"\n").splitlines(keepends=True)
    return hashlib.sha256(b"".join(kept[:lines])).hexdigest() if len(kept) >= lines else None


def _rev(root: Path, *args: str) -> str:
    done = git(root, *args)
    if done.returncode != 0:
        raise PreregError(f"git {args[0]} failed with exit {done.returncode}")
    return done.stdout.decode("ascii").strip()


def tag_records(root: Path) -> list[TagRecord]:
    """A record of each prereg-* tag in `root`, oldest first, for the PROVENANCE.md block.

    Each tag must be annotated, and its manifest must be the leading lines of the manifest in the
    working tree, so that the export's verify can check it; anything else raises PreregError.
    """
    head = (root / MANIFEST).read_bytes()
    records: list[TagRecord] = []
    for tag in reversed(prereg_tags(root)):
        obj = _rev(root, "rev-parse", "--verify", f"refs/tags/{tag}")
        if _rev(root, "cat-file", "-t", obj) != "tag":
            raise PreregError(f"{tag}: not an annotated tag")
        tagged = show(root, f"refs/tags/{tag}", MANIFEST)
        if tagged is None:
            raise PreregError(f"{tag}: the tagged commit has no readable {MANIFEST}")
        lines = len(tagged.replace(b"\r\n", b"\n").splitlines())
        digest = _prefix_digest(head, lines)
        if lines == 0 or digest is None or digest != sha256_lf(tagged):
            raise PreregError(f"{tag}: its {MANIFEST} is not the leading lines of the current one")
        commit = _rev(root, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
        records.append(TagRecord(tag, obj, commit, lines, digest))
    return records


def render_tag_section(root: Path) -> str:
    """The PROVENANCE.md "## Pre-registration tags" block for `root`'s tags (ADR-0039 step 5)."""
    body = "".join(f"{record.line()}\n" for record in tag_records(root))
    return (
        f"{TAG_HEADING}\n\n"
        "One line per `prereg-*` tag of the private repository, oldest first: the tag object id,\n"
        "its target commit, the number of lines its manifest had, and the SHA-256 of that many\n"
        "leading lines of `prereg/MANIFEST.sha256`. `tools/prereg_freeze.py verify` checks the\n"
        "last two against this tree.\n\n"
        f"```text\n{body}```\n"
    )


def parse_tag_section(text: str) -> list[TagRecord]:
    """The records in PROVENANCE.md's tag block; PreregError if it is missing or malformed."""
    lines = text.splitlines()
    starts = [n for n, line in enumerate(lines) if line.rstrip() == TAG_HEADING]
    if len(starts) != 1:
        found = len(starts)
        raise PreregError(f"{PROVENANCE}: expected one '{TAG_HEADING}' heading, found {found}")
    rest = lines[starts[0] + 1 :]
    opening = next((n for n, line in enumerate(rest) if line.startswith(("```", "#"))), None)
    if opening is None or rest[opening] != "```text" or "```" not in rest[opening + 1 :]:
        raise PreregError(f"{PROVENANCE}: the tag block is not a closed ```text fence")
    block = rest[opening + 1 : opening + 1 + rest[opening + 1 :].index("```")]
    records: list[TagRecord] = []
    for line in block:
        match = TAG_RECORD.fullmatch(line)
        if match is None or match[1] in {r.tag for r in records}:
            raise PreregError(f"{PROVENANCE}: a tag line is malformed or repeats a tag: {line!r}")
        records.append(TagRecord(match[1], match[2], match[3], int(match[4]), match[5]))
    if not records:
        raise PreregError(f"{PROVENANCE}: the tag block records no prereg-* tag")
    return records


def manifest(root: Path) -> str:
    target = root / MANIFEST
    if target.exists():
        raise PreregError(f"{MANIFEST} exists; frozen lines are never rewritten (use amend)")
    lines = [f"{_hash(root, rel)}  {rel}\n" for rel in scope_files(root)]
    target.write_text("".join(lines), encoding="utf-8", newline="\n")
    return f"prereg: wrote {MANIFEST} ({len(lines)} files)"


def amend(root: Path, rel: str) -> str:
    target = root / MANIFEST
    if not target.is_file():
        raise PreregError(f"{MANIFEST} does not exist yet")
    if not AMENDMENT.fullmatch(rel):
        raise PreregError(f"{rel} is not prereg/amendments/A-NNNN-<slug>.md")
    digest = _hash(root, rel)
    if digest is None or rel in parse_manifest(target.read_text(encoding="utf-8")):
        raise PreregError(f"{rel} is missing or already listed")
    with target.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(f"{digest}  {rel}\n")
    return f"prereg: appended {rel} to {MANIFEST}"


def _provenance(root: Path, problems: list[str], files: int) -> tuple[list[str], str]:
    """Provenance mode: each recorded tag's line count and prefix digest against the manifest."""
    try:
        records = parse_tag_section((root / PROVENANCE).read_text(encoding="utf-8"))
    except PreregError as exc:
        return [*problems, str(exc)], ""
    head = (root / MANIFEST).read_bytes()
    for earlier, later in itertools.pairwise(records):
        if later.manifest_lines < earlier.manifest_lines:
            problems.append(
                f"{later.tag}: records {later.manifest_lines} manifest lines, fewer than"
                f" {earlier.tag} before it ({earlier.manifest_lines})"
            )
    for record in records:
        digest = _prefix_digest(head, record.manifest_lines)
        if digest is None:
            lines = record.manifest_lines
            problems.append(f"{record.tag}: {MANIFEST} has fewer than {lines} lines")
        elif digest != record.manifest_prefix_sha256:
            problems.append(
                f"{record.tag}: the first {record.manifest_lines} lines of {MANIFEST}"
                f" do not match the digest {PROVENANCE} records"
            )
    total, last = len(head.replace(b"\r\n", b"\n").splitlines()), records[-1]
    if last.manifest_lines != total:
        problems.append(
            f"{MANIFEST} has {total} lines but the last recorded tag, {last.tag}, covers"
            f" {last.manifest_lines}: the export carries a manifest line that no recorded tag"
            " covers, so it was exported between an amendment and its tag"
        )
    summary = (
        f"prereg: provenance mode: {MANIFEST} matches ({files} files);"
        f" {len(records)} recorded tags match its leading lines\n{PRIVATE_ONLY}"
    )
    return problems, summary


def _untagged(head: dict[str, str], problems: list[str]) -> tuple[list[str], str]:
    """State (b): a manifest and no tag, which fails once the manifest lists an amendment."""
    amendments = [rel for rel in head if AMENDMENT.fullmatch(rel)]
    if amendments:
        problems.append(
            f"{MANIFEST} lists {len(amendments)} amendments but no prereg-* tag is present:"
            " a clone without its tags cannot be verified (fetch the tags; a public export"
            f" carries {PROVENANCE})"
        )
    return problems, f"prereg: state (b): {MANIFEST} matches ({len(head)} files); no tag yet"


def _file_problems(root: Path, head: dict[str, str]) -> list[str]:
    """Each listed file that does not match its line, and each scope file the manifest omits."""
    problems = [
        f"{rel}: does not match its line" for rel, d in head.items() if _hash(root, rel) != d
    ]
    try:
        problems += [f"{rel}: not in {MANIFEST}" for rel in scope_files(root) if rel not in head]
    except PreregError as exc:
        problems.append(str(exc))
    return problems


def provenance_problems(root: Path) -> list[str]:
    """Provenance mode's checks on a tree that is not (yet) a repository: no git call is made.

    The export tool runs this on its output before it reports success; the problems found, as
    verify would print them, or a missing manifest or marker.
    """
    if not (root / MANIFEST).is_file() or not (root / PROVENANCE).is_file():
        return [f"{MANIFEST} or {PROVENANCE} is missing"]
    try:
        head = parse_manifest((root / MANIFEST).read_text(encoding="utf-8"))
    except PreregError as exc:
        return [str(exc)]
    return _provenance(root, _file_problems(root, head), len(head))[0]


def verify(root: Path) -> tuple[list[str], str]:
    """The problems found, and the summary line of the state or mode reached."""
    tags = prereg_tags(root)
    marked = (root / PROVENANCE).exists(follow_symlinks=False)
    if marked and tags:
        raise PreregError(
            f"{PROVENANCE} marks a public export, but {len(tags)} prereg-* tags are present;"
            " the marker and the tags never go together"
        )
    if not (root / MANIFEST).is_file():
        if tags or marked:
            found = f"{len(tags)} prereg-* tags exist" if tags else f"{PROVENANCE} is present"
            return [f"{MANIFEST} is missing but {found}"], ""
        return [], "prereg: state (a): no manifest and no prereg-* tag; nothing is frozen yet"
    try:
        head = parse_manifest((root / MANIFEST).read_text(encoding="utf-8"))
    except PreregError as exc:
        return [str(exc)], ""
    problems = _file_problems(root, head)
    if marked:
        return _provenance(root, problems, len(head))
    if not tags:
        return _untagged(head, problems)
    return _tagged(root, tags, head, problems)


def _tagged(
    root: Path, tags: list[str], head: dict[str, str], problems: list[str]
) -> tuple[list[str], str]:
    """State (c): every tag verifies and every file a tag lists is unchanged since that tag."""
    newest: dict[str, tuple[str, str]] = {}
    for tag in tags:
        if not tag_verifies(root, tag):
            problems.append(f"{tag}: does not verify against {SIGNERS}")
        try:
            listed = manifest_at(root, tag)
        except PreregError as exc:
            listed = None
            problems.append(f"{tag}: {exc}")
        for rel, digest in (listed or {}).items():
            newest.setdefault(rel, (tag, digest))
        if listed is None:
            problems.append(f"{tag}: the tagged commit has no readable {MANIFEST}")
    for rel, (tag, digest) in sorted(newest.items()):
        if _hash(root, rel) != digest or head.get(rel) != digest:
            problems.append(f"{rel}: changed since {tag}")
    return problems, f"prereg: state (c): {len(tags)} tags verified; {len(head)} files unchanged"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prereg_freeze.py", description=DESCRIPTION)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("manifest", "amend", "verify", "tags"):
        sub = commands.add_parser(name)
        if name == "amend":
            sub.add_argument("path", help="prereg/amendments/A-NNNN-<slug>.md")
        sub.add_argument("--root", type=Path, default=REPO, help="repository root")
    ns = parser.parse_args(argv)
    try:
        if ns.command == "manifest":
            print(manifest(ns.root))
            return 0
        if ns.command == "amend":
            print(amend(ns.root, ns.path))
            return 0
        if ns.command == "tags":
            print(render_tag_section(ns.root), end="")
            return 0
        problems, summary = verify(ns.root)
    except (PreregError, OSError, ValueError) as exc:
        print(f"prereg: fail closed: {exc}", file=sys.stderr)
        return 2
    for problem in problems:
        print(f"prereg: FAIL {problem}", file=sys.stderr)
    if problems:
        return 1
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
