"""T1's per-repository cohort statistics and their dev release (`docs/t1/adapter-design.md` T1-1).

`derive` runs where the pull and `split/` are (Jeff's Mac). For each repository of
`split/assignment.csv` it reads the verified pages, with `gh_pull`'s attribution rules, and writes
one row of STATS_SCHEMA: counts of PRs by the month they were **created**, which the monthly panel
cannot give. The whole table goes to `sealed/t1_stats.parquet`, because `pre_h_merged` counts
merges up to the pull, so a holdout row carries post-a_r content (T1 void condition). Then, like
`t1_split.py release-dev`, it copies the dev rows to `derived/t1_stats_dev_v1.parquet` and checks
that `sealed/` stayed byte-identical. A PR counts only if it was created inside the pull window,
the filter `gh_pull._months` applies, so the pre-window merges counted here must equal the sum of
the panel's six `merged` values: derive asserts it. The statistics name no account, so no key is
read. Holdout rows of `post_a_*` are written for symmetry and never read (p_a is the dev rows').
Only counts are printed. Exit 0 ok, 2 fail closed.
"""

import argparse
import csv
import hashlib
import json
import statistics
import sys
from collections.abc import Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

if not __package__:  # run as `python tools/data/t1_stats.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.data import gh_pull

SEALED, RELEASED = "sealed/t1_stats.parquet", "derived/t1_stats_dev_v1.parquet"
PANEL = "derived/panel_v1.parquet"
COUNTS = (
    "pre_h_created",  # pre-window PRs not in A (p_h's denominator)
    "pre_h_merged",  # of those, merged by the pull (p_h's numerator)
    "pre_h_created_nobot",  # the same without authors whose login ends in [bot] (sensitivity b)
    "pre_h_merged_nobot",
    "carry_merged",  # PRs merged in month a_r-6 (Reporting's carry-over share)
    "carry_from_extra",  # of those, created in month a_r-7
    "post_a_created",  # agent PRs created in months a_r+1 and a_r+2 (p_a, dev only)
    "post_a_merged",
)
MEDIANS = ("pre_ttm_median_h", "pre_ttm_median_h_nobot")  # over PRs merged in the pre-window
STATS_SCHEMA = pa.schema(
    [
        ("repo_key", pa.string()),
        *[(c, pa.int64()) for c in COUNTS],
        *[(m, pa.float64()) for m in MEDIANS],
    ]
)


class FailClosedError(Exception):
    """An input does not check out, or an output exists: exit 2."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stats(job: Mapping[str, Any], prs: Mapping[int, Any], rules: Any) -> tuple[dict[str, Any], int]:
    """(one STATS_SCHEMA row, its count of pre-window merges) for one repository's PRs."""
    adoption = gh_pull.month_index(job["adoption"])
    first = adoption - gh_pull.PRE_MONTHS
    pre, post = range(first, adoption), range(adoption + 1, adoption + gh_pull.POST_MONTHS + 1)
    row: dict[str, Any] = {"repo_key": job["repo_key"], **dict.fromkeys(COUNTS, 0)}
    ttm: list[float] = []
    ttm_nobot: list[float] = []
    for number, pr in prs.items():
        if not job["window_start"] <= pr["createdAt"] < job["window_end"]:
            continue
        bot = ((pr.get("author") or {}).get("login") or "").endswith("[bot]")
        agent = (job["repo_key"], number) in rules.agent_prs or rules.listed(pr.get("author"))
        created, merged_at = gh_pull.month_index(pr["createdAt"]), pr.get("mergedAt")
        if created in pre and not agent:
            row["pre_h_created"] += 1
            row["pre_h_merged"] += bool(merged_at)
            row["pre_h_created_nobot"] += not bot
            row["pre_h_merged_nobot"] += bool(merged_at) and not bot
        if created in post and agent:
            row["post_a_created"] += 1
            row["post_a_merged"] += bool(merged_at)
        if not merged_at:
            continue
        merged = gh_pull.month_index(merged_at)
        if merged in pre:
            hours = gh_pull._hours(pr["createdAt"], merged_at)
            ttm.append(hours)
            if not bot:
                ttm_nobot.append(hours)
        if merged == first:
            row["carry_merged"] += 1
            row["carry_from_extra"] += created == first - gh_pull.EXTRA_MONTHS
    row["pre_ttm_median_h"] = statistics.median(ttm) if ttm else None
    row["pre_ttm_median_h_nobot"] = statistics.median(ttm_nobot) if ttm_nobot else None
    return row, len(ttm)


def _assignment(root: Path) -> dict[str, str]:
    """repo_key -> side, from split/ checked against split.json."""
    split = root / "split"
    summary = json.loads((split / "split.json").read_text(encoding="utf-8"))
    if _sha256(split / "assignment.csv") != summary["assignment_sha256"]:
        raise FailClosedError("split/assignment.csv does not match split.json")
    with (split / "assignment.csv").open(encoding="utf-8", newline="") as handle:
        return {row["repo"]: row["side"] for row in csv.DictReader(handle)}


def derive(
    root: Path,
    agent_prs: set[tuple[str, int]],
    agent_logins: set[str],
    logins_sha256: str | None,
) -> dict[str, Any]:
    """The module docstring's `derive`: (repositories, dev rows, sealed SHA-256)."""
    sealed, out = root / SEALED, root / RELEASED
    if sealed.exists() or out.exists():
        raise FailClosedError(f"{SEALED} or {RELEASED} exists; the statistics are derived once")
    manifest = root / gh_pull.DERIVE_MANIFEST
    used = json.loads(manifest.read_bytes())["agent_logins_sha256"] if manifest.is_file() else None
    if logins_sha256 is None or used != logins_sha256:
        raise FailClosedError(f"{gh_pull.DERIVE_MANIFEST} was not built from this login list")
    sides = _assignment(root)
    panel = pq.read_table(root / PANEL, columns=["repo_key", "merged"]).to_pylist()
    merged_pre: dict[str, int] = {}
    for r in panel:
        merged_pre[r["repo_key"]] = merged_pre.get(r["repo_key"], 0) + r["merged"]
    rules = gh_pull._Rules(b"", frozenset(agent_prs), frozenset(agent_logins))  # no pseudonyms
    rows = []
    with gh_pull.exclusive(root), closing(gh_pull._ledger(root)) as db:
        jobs = {
            j["repo_key"]: j
            for j in db.execute("SELECT * FROM jobs WHERE phase = 'prs' AND status = 'done'")
        }
        if missing := [k for k in sides if k not in jobs]:
            raise FailClosedError(f"{len(missing)} split repositories have no done PR job")
        for key in sorted(sides):  # errors name no repository
            prs = gh_pull._pull_requests(gh_pull._verified_pages(root, db, key))
            row, count = stats(jobs[key], prs, rules)
            if count != merged_pre.get(key, 0):
                raise FailClosedError("a repository's pre-window merges differ from the panel's")
            rows.append(row)
        dev = [r for r in rows if sides[r["repo_key"]] == "dev"]
        if not dev or len(dev) != list(sides.values()).count("dev"):
            raise FailClosedError("the dev rows are not exactly the split's dev repositories")
        staged = [path.with_name(path.name + ".tmp") for path in (sealed, out)]
        for path in staged:
            path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(rows, schema=STATS_SCHEMA), staged[0])
        pq.write_table(pa.Table.from_pylist(dev, schema=STATS_SCHEMA), staged[1])
        before = _sha256(staged[0])
        staged[0].replace(sealed)  # both are written before either is in place; if a run stops
        staged[1].replace(out)  # between these two lines, delete both files and run again
        if _sha256(sealed) != before:
            out.unlink()
            raise FailClosedError(f"{SEALED} changed during the release; nothing was released")
    return {"repositories": len(rows), "dev": len(dev), "sealed_sha256": before}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="t1_stats.py", description=__doc__)
    parser.add_argument("--data-root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("derive", help="write sealed/t1_stats.parquet and release its dev rows")
    args = parser.parse_args(argv)
    try:
        root = gh_pull.data_root(args.data_root)
        logins, used = gh_pull._agent_logins(gh_pull.AGENT_LOGINS)
        agent_prs = gh_pull._agent_prs(gh_pull._aidev_table(root))
        done = derive(root, agent_prs, logins, used)
        print(f"t1_stats: {done['repositories']} repositories in {SEALED}")
        print(f"{SEALED} sha256 {done['sealed_sha256']}")
        print(f"{done['dev']} dev rows released to {RELEASED}")
    except (FailClosedError, gh_pull.FailClosedError) as exc:
        print(f"t1_stats: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:  # its path can name a repository's raw page: print the type only
        print(f"t1_stats: {type(exc).__name__} reading an input", file=sys.stderr)
        return 2
    except (ValueError, KeyError) as exc:  # bad JSON or a missing key
        print(f"t1_stats: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
