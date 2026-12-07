"""T1 steps that need the export key, on Jeff's Mac only (A-0001 Change 3; S34-F2, S34-F4-F6).

Each command reads `$BINDLINE_EXPORT_KEY` as `derived_export.py write` does and writes or prints a
repository only as its `repo_hid`; names come from the pinned AIDev table, whose SHA-256 is checked
against `data-manifests/aidev.json` first (T1 line 33).
- `match`: every row of `eligible_repos.csv` matches exactly one step-0 candidate, no two candidates
  share a `repo_hid`, and every candidate has a row; anything else stops (S34-F5, A-0001 line 66).
  `t1_split.py draw` runs the same match before it ranks names.
- `agent-mix`: T1 line 75's measure (repositories with an AIDev PR of that agent opened in a_r+1 to
  a_r+2) over the eligible rows, after the match; only counts are printed (S34-F4). The same
  measure over step 0's two conditions is printed beside T1's own numbers as a check.
- `exclusions NAMES_CSV --out CSV`: deviation-2 `repo,reason` (names, Mac-only) to `repo_hid,reason`
  for `t1_funnel.py build --exclusions` (S34-F6).
- `pull-manifest --out JSON`: `github-pull.json` (T1 line 35): the hash of each query text, the pull
  dates (first and last fetch), totals, and one sorted list with each page's SHA-256 keyed as
  HMAC-SHA-256 under the export key (its hex text is the message). No repo_hid, per-repo count or
  fetch time: they would link rows to the public name list (Fable B1; A33-F2, Jeff's Y A-33d), and
  only the Mac can check an entry. The same ledger and key give the same bytes. It refuses while
  any ledger job is todo or running. Exit 0 ok, 2 fail closed.
"""

import argparse
import csv
import hashlib
import hmac
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from contextlib import closing
from pathlib import Path

import pyarrow.parquet as pq

if not __package__:  # run as `python tools/data/t1_keyed.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.data import derived_export, gh_pull, licence_fetch, t1_funnel

T1_MIX = {"OpenAI_Codex": 971, "Devin": 354, "Copilot": 315, "Cursor": 71, "Claude_Code": 59}
T1_MEET = 1580  # T1 line 75: the base of those counts, before the left-censoring exclusion
QUERIES = {
    "licence": licence_fetch.QUERY,
    "prs": gh_pull.PR_QUERY,
    "reviews": gh_pull.REVIEWS_QUERY,
}


class FailClosedError(Exception):
    """A match, an input or an output does not check out: exit 2."""


def aidev_table(root: Path) -> Path:
    """The pinned `all_pull_request` file, refused unless its SHA-256 equals the pin's."""
    table = gh_pull._aidev_table(root)
    pin = json.loads(gh_pull.AIDEV_MANIFEST.read_text(encoding="utf-8"))
    want = [f["sha256"] for f in pin["files"] if f["path"] == table.name]
    digest = hashlib.sha256()
    with table.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    if [digest.hexdigest()] != want:
        raise FailClosedError(f"{table.name} differs from data-manifests/aidev.json")
    return table


def match(rows: Sequence[t1_funnel.Row], names: Iterable[str], key: bytes) -> dict[str, str]:
    """repo_hid -> AIDev name, one-to-one in both directions, or FailClosedError."""
    by_hid: dict[str, list[str]] = defaultdict(list)
    for name in names:
        by_hid[derived_export.repo_hid(key, name)].append(name)
    hids = [r.repo for r in rows]
    if not all(t1_funnel.HID.fullmatch(h) for h in hids):
        raise FailClosedError("eligible_repos.csv must hold repo_hid rows only")
    if [h for h, n in by_hid.items() if len(n) > 1] or len(set(hids)) != len(hids):
        raise FailClosedError("two step-0 candidates or two rows share a repo_hid")
    if unknown := set(hids) - by_hid.keys():
        raise FailClosedError(f"{len(unknown)} rows match no step-0 candidate (another key?)")
    if missing := by_hid.keys() - set(hids):
        raise FailClosedError(f"{len(missing)} step-0 candidates have no row: the draw stops")
    return {h: by_hid[h][0] for h in hids}


def step0_names(table: Path) -> list[str]:
    return [c.repo_key for c in gh_pull.candidates(table)[0]]


def post_agents(table: Path) -> dict[str, set[str]]:
    """Agents with a PR opened in a_r+1 to a_r+2, for repositories meeting step 0's conditions."""
    cols = pq.read_table(table, columns=["repo_url", "created_at", "agent"]).to_pydict()
    seen: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for url, created, agent in zip(
        cols["repo_url"], cols["created_at"], cols["agent"], strict=True
    ):
        seen[gh_pull.repo_key(url)].append((gh_pull.month_index(str(created)), str(agent)))
    out, last = {}, gh_pull.month_index(gh_pull.LAST_MONTH)
    for repo, found in seen.items():
        a_r = min(m for m, _ in found)
        post = [agent for m, agent in found if a_r < m <= a_r + gh_pull.POST_MONTHS]
        if a_r + gh_pull.POST_MONTHS <= last and len(post) >= gh_pull.MIN_POST_AGENT_PRS:
            out[repo] = set(post)
    return out


def mix_line(label: str, agents: Iterable[set[str]]) -> str:
    sets = list(agents)
    counts = Counter(a for s in sets for a in s)
    cells = ", ".join(f"{a} {counts[a]}" for a in sorted(counts.keys() | T1_MIX.keys()))
    return f"{label}: {len(sets)} repositories; {cells}"


def exclusions(path: Path, out: Path, names: Iterable[str], key: bytes) -> int:
    """Write `repo_hid,reason` from a Mac-only `repo,reason` file of step-0 candidate names."""
    candidates = set(names)
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    lines = []
    for n, row in enumerate(rows, 2):
        repo, reason = row["repo"].strip().lower(), row["reason"].strip()
        if repo not in candidates or any(p in reason.lower() for p in repo.split("/")):
            raise FailClosedError(
                f"{path.name}:{n}: not a step-0 candidate, or its reason names it"
            )
        lines.append([derived_export.repo_hid(key, repo), reason])
    if out.exists():
        raise FailClosedError(f"{out} exists")
    with out.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows([["repo_hid", "reason"], *sorted(lines)])
    try:
        return len(t1_funnel.read_exclusions(out))  # repo_hid, once each, reason pattern
    except t1_funnel.FailClosedError:
        out.unlink()
        raise


def page_hmac(key: bytes, sha256: str) -> str:
    """A page's entry: HMAC-SHA-256 under the export key of its SHA-256's lower-case hex text."""
    return hmac.new(key, sha256.encode(), hashlib.sha256).hexdigest()


def pull_manifest(root: Path, key: bytes) -> bytes:
    """`github-pull.json`: the whole pull's header and one sorted list of keyed page hashes."""
    uri = (root / derived_export.INPUTS[0]).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        sql = "SELECT count(*) FROM jobs WHERE status IN ('todo', 'running')"
        if busy := db.execute(sql).fetchone()[0]:  # as derived_export.write (Fable m3)
            raise FailClosedError(f"the pull is not finished: {busy} ledger jobs todo or running")
        meta = dict(db.execute("SELECT key, value FROM meta").fetchall())
        pages = db.execute("SELECT repo_key, sha256, fetched_utc FROM pages").fetchall()
    fetched = sorted(t for *_, t in pages)  # only the first and last fetch times are kept
    doc = {
        "pull_id": meta.get("pull_id"),
        "ledger_created_utc": meta.get("created_utc"),
        "first_fetched_utc": fetched[0] if fetched else None,
        "last_fetched_utc": fetched[-1] if fetched else None,
        "query_sha256": {k: hashlib.sha256(q.encode()).hexdigest() for k, q in QUERIES.items()},
        "repositories": len({r for r, *_ in pages}),
        "pages": len(pages),
        "page_hmac_sha256": sorted(page_hmac(key, sha) for _, sha, _ in pages),
    }
    blob = (json.dumps(doc, indent=1) + "\n").encode()
    if b"/" in blob or derived_export.LEAK.search(blob):
        raise FailClosedError("github-pull.json would hold a path or a login-like byte")
    return blob


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="t1_keyed.py", description=__doc__)
    parser.add_argument("--data-root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("match", "agent-mix"):
        sub.add_parser(name).add_argument("--eligible", type=Path, default=t1_funnel.OUT)
    first = sub.add_parser("exclusions", help="repo,reason (names) to repo_hid,reason")
    first.add_argument("names", type=Path)
    first.add_argument("--out", type=Path, required=True)
    sub.add_parser("pull-manifest").add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        root, key = gh_pull.data_root(args.data_root), derived_export.export_key()
        if args.command == "pull-manifest":
            if args.out.exists():
                raise FailClosedError(f"{args.out} exists")
            blob = pull_manifest(root, key)
            args.out.write_bytes(blob)
            print(f"pull-manifest: {args.out.name} sha256 {hashlib.sha256(blob).hexdigest()}")
        elif args.command == "exclusions":
            count = exclusions(args.names, args.out, step0_names(aidev_table(root)), key)
            print(f"exclusions: {count} rows in {args.out}")
        else:
            table, rows = aidev_table(root), t1_funnel.load(args.eligible)
            names = match(rows, step0_names(table), key)  # repo_hid -> name
            print(f"match: {len(rows)} rows, one-to-one with {len(names)} step-0 candidates")
            if args.command == "agent-mix":
                agents = post_agents(table)
                t1 = ", ".join(f"{a} {n}" for a, n in sorted(T1_MIX.items()))
                print(mix_line("agent mix, step 0's two conditions", agents.values()))
                print(f"T1 line 75 at the pin: {T1_MEET} repositories; {t1}")
                eligible = [agents[names[r.repo]] for r in rows if not r.stage]
                print(mix_line("agent mix, eligible", eligible))
    except (
        FailClosedError,
        derived_export.FailClosedError,
        gh_pull.FailClosedError,
        t1_funnel.FailClosedError,
    ) as exc:
        print(f"t1_keyed: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        print(f"t1_keyed: {type(exc).__name__}", file=sys.stderr)  # its text may name a repository
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
