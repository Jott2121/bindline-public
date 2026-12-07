"""T1's dev/holdout split and the dev release from `sealed/` (plan §4.6; T1 lines 64-69, 125).

`draw` ranks the eligible repositories in `eligible_repos.csv` by the SHA-256 of `<name>:<salt>`
(flag M3-F1) and puts the first floor(0.3 n) in dev (T1 lines 65-67). The salt is the full commit
SHA that the tag named exactly `prereg-v1` points to (T1 line 66, COMMON §6). `draw` refuses unless
that tag verifies against `.github/allowed_signers`, or `--salt` is given and the tag is absent
from the clone, verifies, or `--tag-unverified` is passed. The salt must equal ADR-0010's record at
HEAD, and an explicit salt must equal the tag's commit wherever the tag exists. It also refuses
unless the split ADR quotes the SHA-256 of the eligible list, `github-pull.json` and
`agent_logins.txt` (T1 line 69), the ADR and the two manifests are committed and unchanged at
HEAD, and `derived/manifest.json` shows that `gh_pull.py derive` used that `agent_logins.txt`. It
writes `split/` under the data root, with HEAD's commit and whether the tree was clean, which also
stops `gh_pull.py derive`. The draw reads public names and that one hash, so it runs wherever
`derived/manifest.json` is; every machine gets the same `assignment.csv`. Rows keyed by `repo_hid`
(A-0001 Change 3) are first matched to AIDev names under the export key by `t1_keyed.match`, one
to one both ways, so that draw runs on Jeff's Mac only; deviation-2 sides print by `repo_hid`.

`release-dev` runs where `sealed/` is (Jeff's Mac): it copies the dev repositories' rows (months
a_r to a_r+2) of `sealed/post_window.parquet` to `derived/post_window_dev_v1.parquet`. The read
filters on `repo_key` and the rows returned must be exactly the dev repositories', so no holdout
row is returned to the tool or written; the file reader may decode holdout rows in its own buffers
(flag M3-F6). `sealed/` stays byte-identical (T1 line 125). Only counts are printed. Exit 0 ok, 2
fail closed.
"""

import argparse
import csv
import hashlib
import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

if not __package__:  # run as `python tools/data/t1_split.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bindline.prereg.manifest import git, show, tag_verifies
from tools.data import derived_export, gh_pull, t1_funnel, t1_keyed

REPO = Path(__file__).resolve().parents[2]
TAG = "prereg-v1"
ADR_0010 = "docs/adr/0010-prereg-v1-frozen.md"
SALT_ROW = re.compile(r"^\| Commit C, the T1 split salt \| `([0-9a-f]{40})` \|$", re.MULTILINE)
SHA1 = re.compile(r"[0-9a-f]{40}")
HASHED = ("data-manifests/github-pull.json", "data-manifests/agent_logins.txt")
SEALED, RELEASED = "sealed/post_window.parquet", "derived/post_window_dev_v1.parquet"


class FailClosedError(Exception):
    """The salt, the split ADR or an input does not check out: exit 2."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def committed(root: Path, rel: str) -> bytes:
    """`rel` as committed at HEAD; the working-tree copy must be byte-identical."""
    blob = show(root, "HEAD", rel)
    if blob is None or blob != (root / rel).read_bytes():
        raise FailClosedError(f"{rel} is not committed, or differs from HEAD")
    return blob


def head_state(root: Path) -> dict[str, Any]:
    """HEAD's commit and whether `git status --porcelain` is empty, for split.json."""
    head = git(root, "rev-parse", "HEAD").stdout.decode().strip()
    return {"head": head, "clean_tree": not git(root, "status", "--porcelain").stdout}


def resolve_salt(root: Path, explicit: str | None, *, unverified: bool = False) -> tuple[str, str]:
    """(salt, source): T1's rule, checked against ADR-0010 at HEAD and, if present, the tag."""
    record = SALT_ROW.search(committed(root, ADR_0010).decode())
    if record is None:
        raise FailClosedError(f"{ADR_0010} has no 'Commit C, the T1 split salt' row")
    done = git(root, "rev-parse", "--verify", "--quiet", f"refs/tags/{TAG}^{{commit}}")
    tagged = done.stdout.decode().strip() if done.returncode == 0 else ""
    verified = bool(tagged) and tag_verifies(root, TAG)
    if explicit is None:
        if not verified:
            raise FailClosedError(f"tag {TAG} is missing or does not verify; pass --salt SHA")
        salt, source = tagged, f"tag {TAG}, verified"
    elif not SHA1.fullmatch(explicit) or (tagged and explicit != tagged):
        raise FailClosedError(f"--salt must be 40 lower-case hex and equal {TAG}'s commit")
    elif tagged and not verified and not unverified:
        raise FailClosedError(f"tag {TAG} does not verify; --tag-unverified accepts --salt anyway")
    else:
        state = "verified" if verified else "not verified (--tag-unverified)"
        state = f"equals tag {TAG}, {state}" if tagged else f"tag {TAG} absent in this clone"
        salt, source = explicit, f"explicit --salt, {state}"
    if salt != record[1]:
        raise FailClosedError(f"salt {salt} differs from ADR-0010's record {record[1]}")
    return salt, source


def check_split_adr(root: Path, adr: str, eligible: Path) -> dict[str, str]:
    """The three SHA-256 the split ADR must quote; it and HASHED must be unchanged at HEAD."""
    text = committed(root, adr).decode()
    digests = {"eligible_repos.csv": _sha256(eligible)}
    digests |= {Path(rel).name: hashlib.sha256(committed(root, rel)).hexdigest() for rel in HASHED}
    if missing := [name for name, d in digests.items() if d not in text]:
        raise FailClosedError(f"the split ADR does not quote the SHA-256 of {missing}")
    return digests


def check_derive(data_root: Path, logins_sha256: str) -> None:
    """Refuse unless `gh_pull.py derive` built the panel from the committed `agent_logins.txt`."""
    path = data_root / gh_pull.DERIVE_MANIFEST
    used = json.loads(path.read_bytes())["agent_logins_sha256"] if path.is_file() else "missing"
    if used != logins_sha256:
        raise FailClosedError(
            f"{gh_pull.DERIVE_MANIFEST} has agent_logins.txt {used or 'absent'}, not the"
            f" committed {logins_sha256}: run gh_pull.py derive again before the draw"
        )


def rank(names: Iterable[str], salt: str) -> list[tuple[str, str]]:
    """(hex digest, name) in ascending digest order (T1 line 66)."""
    return sorted((hashlib.sha256(f"{n}:{salt}".encode()).hexdigest(), n) for n in names)


def dev_count(n: int) -> int:
    return n * 3 // 10  # floor(0.3 n), exactly


def would_be(
    eligible: Sequence[str], named: Sequence[str], salt: str, labels: Mapping[str, str]
) -> list[str]:
    """Deviation-2 sides (T1 line 130), read both ways (flag M3-F4), each by its label."""
    lines = []
    for name in named:
        sides = []
        for pool in ([*eligible, name], [*eligible, *named]):
            order = [n for _, n in rank(pool, salt)]
            sides.append("dev" if order.index(name) < dev_count(len(pool)) else "holdout")
        label = labels.get(name, name)
        lines.append(f"{label}: {sides[0]} if restored alone, {sides[1]} if all are restored")
    return lines


def named_rows(
    data_root: Path, rows: Sequence[t1_funnel.Row]
) -> tuple[list[t1_funnel.Row], dict[str, str]]:
    """repo_hid rows renamed to their AIDev names under the export key, and name -> repo_hid."""
    table = t1_keyed.aidev_table(data_root)
    hids = t1_keyed.match(rows, t1_keyed.step0_names(table), derived_export.export_key())
    return [replace(r, repo=hids[r.repo]) for r in rows], {n: h for h, n in hids.items()}


def draw(
    data_root: Path,
    rows: Sequence[t1_funnel.Row],
    salt: str,
    meta: dict[str, Any],
    labels: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    if any(t1_funnel.HID.fullmatch(r.repo) for r in rows):
        raise FailClosedError(
            "the rows are repo_hid; the draw ranks AIDev names (T1 line 65): match them first"
        )
    eligible = [r.repo for r in rows if not r.stage]
    if any(n != n.lower() for n in eligible) or len(set(eligible)) != len(eligible):
        raise FailClosedError("eligible names must be unique and lower-case (T1 line 65)")
    if len(eligible) < 30:  # noqa: PLR2004 - T1 line 25: cancelled, no split
        raise FailClosedError(f"n = {len(eligible)} < 30: T1 is cancelled, so no split is drawn")
    target = data_root / "split"
    if target.exists():
        raise FailClosedError(f"{target} exists; the split is drawn once")
    ranked, n_dev = rank(eligible, salt), dev_count(len(eligible))
    lines = ["repo,digest,rank,side\n"]
    lines += [
        f"{n},{d},{i},{'dev' if i <= n_dev else 'holdout'}\n" for i, (d, n) in enumerate(ranked, 1)
    ]
    blob = "".join(lines).encode()
    named = [r.repo for r in rows if r.stage == "deviation-2"]
    summary = {
        **meta,
        "salt": salt,
        "n": len(ranked),
        "dev": n_dev,
        "holdout": len(ranked) - n_dev,
        "assignment_sha256": hashlib.sha256(blob).hexdigest(),
        "deviation_2": would_be(eligible, named, salt, labels or {}),
    }
    stage = data_root / ".split.partial"
    stage.mkdir(parents=True)
    (stage / "assignment.csv").write_bytes(blob)
    (stage / "split.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    stage.rename(target)
    return summary


def release_dev(data_root: Path) -> tuple[int, int, str]:
    """(rows copied, dev repositories, sealed SHA-256): the module docstring's `release-dev`."""
    split, sealed, out = data_root / "split", data_root / SEALED, data_root / RELEASED
    summary = json.loads((split / "split.json").read_text(encoding="utf-8"))
    if _sha256(split / "assignment.csv") != summary["assignment_sha256"]:
        raise FailClosedError("split/assignment.csv does not match split.json")
    if out.exists():
        raise FailClosedError(f"{out} exists; the dev rows were already released")
    with (split / "assignment.csv").open(encoding="utf-8", newline="") as handle:
        dev = sorted(row["repo"] for row in csv.DictReader(handle) if row["side"] == "dev")
    with gh_pull.exclusive(data_root):
        before = _sha256(sealed)
        table = pq.read_table(sealed, filters=[("repo_key", "in", dev)])
        if table.schema.names != gh_pull.PANEL_SCHEMA.names:
            raise FailClosedError(f"{SEALED} does not have the panel's columns")
        keys = set(table.column("repo_key").to_pylist())
        if missing := set(dev) - keys:
            raise FailClosedError(f"{len(missing)} dev repositories have no row in {SEALED}")
        if extra := keys - set(dev):  # fail closed even if the reader's filter ever fails open
            raise FailClosedError(f"the read returned {len(extra)} non-dev repositories")
        out.parent.mkdir(parents=True, exist_ok=True)
        temp = out.with_name(out.name + ".tmp")
        pq.write_table(table, temp)
        if _sha256(sealed) != before:
            temp.unlink()
            raise FailClosedError(f"{SEALED} changed during the release; nothing was released")
        temp.replace(out)
    return table.num_rows, len(dev), before


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="t1_split.py", description=__doc__)
    parser.add_argument("--data-root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    first = sub.add_parser("draw", help="draw the split into split/ under the data root")
    first.add_argument("--split-adr", required=True, help="repo-relative path of the split ADR")
    first.add_argument("--eligible", type=Path, default=t1_funnel.OUT)
    first.add_argument("--salt", help=f"the full commit SHA of {TAG}, if the tag cannot verify")
    first.add_argument("--tag-unverified", action="store_true", help=f"use --salt if {TAG} fails")
    sub.add_parser("release-dev", help="copy dev post-window rows from sealed/ to derived/")
    args = parser.parse_args(argv)
    try:
        root = gh_pull.data_root(args.data_root)  # the pull's root rule
        if args.command == "draw":
            salt, source = resolve_salt(REPO, args.salt, unverified=args.tag_unverified)
            digests = check_split_adr(REPO, args.split_adr, args.eligible)
            check_derive(root, digests["agent_logins.txt"])
            meta = {"salt_source": source, "split_adr": args.split_adr, "sha256": digests}
            meta |= head_state(REPO)
            meta["drawn_utc"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            listed, labels = t1_funnel.load(args.eligible), dict[str, str]()
            if listed and all(t1_funnel.HID.fullmatch(r.repo) for r in listed):
                listed, labels = named_rows(root, listed)  # on the Mac: needs the export key
            done = draw(root, listed, salt, meta, labels)
            print(f"draw: n = {done['n']}, dev {done['dev']}, holdout {done['holdout']}")
            print(f"salt {salt} ({source}); assignment sha256 {done['assignment_sha256']}")
            print("\n".join(done["deviation_2"]))
        else:
            rows, repos, digest = release_dev(root)
            print(f"release-dev: {rows} rows of {repos} dev repositories in {RELEASED}")
            print(f"{SEALED} unchanged, sha256 {digest}")
    except (
        FailClosedError,
        gh_pull.FailClosedError,
        t1_funnel.FailClosedError,
        t1_keyed.FailClosedError,
        derived_export.FailClosedError,
    ) as exc:
        print(f"t1_split: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as exc:  # a missing file, bad JSON or a missing key
        print(f"t1_split: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
