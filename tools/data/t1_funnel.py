"""T1's licence filter, eligibility funnel and K1 count (plan §4.4, §4.6; T1 Data; W1-40).

`build EXPORT_DIR` reads a D3 export as `derived_export.py` writes it (its self-check and
MANIFEST.sha256 must pass), puts each step-0 candidate at the first funnel stage that removes it
(T1 lines 49-57, 129-130) and writes `eligible_repos.csv`, keyed by `repo_hid` only (A-0001 Change
3): no owner or name, no licence column, and one reason for every step-3 row (A-0003). `count CSV`
prints the funnel and K1 (T1 lines 24-27) from that file alone. `--aidev` (the agent mix, T1 line
75) refuses: matching AIDev names to `repo_hid` needs the export key, which this tool never reads;
`t1_keyed.py agent-mix` counts it on the Mac. No raw page, `sealed/` or secret is read, so it runs
on the box from the export or on the Mac. Exit 0 ok, 2 fail closed.
"""

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

if not __package__:  # run as `python tools/data/t1_funnel.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.data import derived_export, gh_pull, licence_fetch

OUT = Path(__file__).resolve().parents[2] / "data-manifests" / "eligible_repos.csv"
COLUMNS = ["repo_hid", "step_passed", "excluded_at", "reason"]  # no licence: A-0003
INPUTS = tuple(derived_export.COLUMNS)  # repos.csv, panel_pre.csv, eligibility.csv
HID = re.compile(derived_export.ID)  # 64 lower-case hex: no owner or name (A-0001 line 63)
T1_CANDIDATES = 1541  # T1 line 40, measured at the pin
MIN_MERGED, MIN_REVIEWED_MONTHS = 20, 4  # T1 line 54
STAGES = {  # funnel order -> the last eligibility step a repository removed there had passed
    "unfetched-licence": 0,  # allowed deviation 1 (T1 line 129): the licence page
    "step-1": 0,  # not resolvable (T1 line 51)
    "step-2": 1,  # a fork or archived (T1 line 52)
    "step-3": 2,  # licence not on the allowlist (T1 line 53)
    "gone-prs": 3,  # resolved at the licence check, not in the PR pull: flag M3-F2
    "unfetched-prs": 3,  # allowed deviation 1: a PR page
    "step-4": 3,  # pre-window activity (T1 line 54)
    "step-5": 4,  # agent PRs opened in the post-window (T1 line 55)
    "deviation-2": 5,  # a named exclusion with its reason (T1 line 130)
}
LOST = {"failed": "not fetched after retries", "gone": "did not resolve"}  # pull job statuses
LICENCE = "licence not on the allowlist"  # every step-3 row: no SPDX id (A-0003)
REASON = re.compile(r"[A-Za-z0-9 ,.;:()'_-]{1,120}")  # deviation-2: no login, URL or owner/name


class FailClosedError(Exception):
    """An input is missing, inconsistent or unsafe: exit 2."""


@dataclass(frozen=True)
class Row:
    repo: str  # the repo_hid in eligible_repos.csv
    stage: str  # "" when eligible
    reason: str

    def cells(self) -> list[str]:
        passed = STAGES[self.stage] if self.stage else 5
        return [self.repo, str(passed), self.stage, self.reason]


def _read(path: Path, needed: Sequence[str]) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    if missing := [c for c in needed if c not in (reader.fieldnames or [])]:
        raise FailClosedError(f"{path.name} lacks columns {missing}")
    return rows


def _once(name: str, keys: Sequence[object]) -> None:
    if dup := [k for k, n in Counter(keys).items() if n > 1]:
        raise FailClosedError(f"{name} repeats {len(dup)} keys, e.g. {dup[0]}")


def _stage(  # noqa: PLR0911 - one return per funnel stage; ("", "") means eligible
    job: Mapping[str, str], months: Mapping[str, Mapping[str, str]], opened: int | None
) -> tuple[str, str]:
    key, phase, status, spdx = job["repo_hid"], job["phase"], job["status"], job["spdx"]
    if phase == "licence" and status in LOST:
        return ("unfetched-licence" if status == "failed" else "step-1"), LOST[status]
    allowed = licence_fetch.allowed(spdx or None)
    if job["allowed"] != str(int(allowed)):
        raise FailClosedError(f"{key}: the ledger's allowlist flag disagrees with T1's allowlist")
    removed = job["is_fork"] == "1" or job["is_archived"] == "1" or not allowed
    if removed != (phase == "licence"):
        raise FailClosedError(f"{key}: phase {phase} contradicts its licence facts")
    if job["is_fork"] == "1" or job["is_archived"] == "1":
        return "step-2", "fork" if job["is_fork"] == "1" else "archived"
    if not allowed:
        return "step-3", LICENCE
    if status in LOST:
        return ("unfetched-prs" if status == "failed" else "gone-prs"), LOST[status]
    adoption = gh_pull.month_index(job["adoption"])
    pre = [gh_pull.month_text(m) for m in range(adoption - gh_pull.PRE_MONTHS, adoption)]
    if sorted(months) != pre or opened is None:
        raise FailClosedError(f"{key}: the export lacks its six pre-window months or step-5 count")
    if sum(int(months[m]["merged"]) for m in pre) < MIN_MERGED:
        return "step-4", f"fewer than {MIN_MERGED} merged PRs in the pre-window"
    if sum(int(months[m]["reviewers_primary"]) > 0 for m in pre) < MIN_REVIEWED_MONTHS:
        return "step-4", f"a reviewer in fewer than {MIN_REVIEWED_MONTHS} of the 6 months"
    if opened < gh_pull.MIN_POST_AGENT_PRS:
        return "step-5", f"fewer than {gh_pull.MIN_POST_AGENT_PRS} agent PRs opened"
    return "", ""


def build(export: Path, exclusions: Mapping[str, str]) -> list[Row]:
    """One row per step-0 candidate in the export, sorted by repo_hid."""
    try:  # exact files, headers, every cell (repo_hid is 64 hex), login bytes, the manifest
        derived_export.self_check(export)
    except derived_export.FailClosedError as exc:
        raise FailClosedError(f"the export fails its self-check: {exc}") from exc
    jobs, panel, rows = (_read(export / n, list(derived_export.COLUMNS[n])) for n in INPUTS)
    _once(INPUTS[0], [j["repo_hid"] for j in jobs])
    _once(INPUTS[1], [(r["repo_hid"], r["month"]) for r in panel])
    _once(INPUTS[2], [r["repo_hid"] for r in rows])
    months: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
    for r in panel:
        months[r["repo_hid"]][r["month"]] = r
    opened = {r["repo_hid"]: int(r["opened_agent_post"]) for r in rows}
    done = {j["repo_hid"] for j in jobs if (j["phase"], j["status"]) == ("prs", "done")}
    if stray := (months.keys() | opened.keys()) - done:
        raise FailClosedError(
            f"panel or eligibility rows for {len(stray)} repo_hid without a done job"
        )
    if busy := [j["repo_hid"] for j in jobs if j["status"] in ("todo", "running")]:
        raise FailClosedError(f"the pull is not finished: {len(busy)} jobs todo or running")
    out = []
    for job in sorted(jobs, key=lambda j: j["repo_hid"]):
        key = job["repo_hid"]
        stage, reason = _stage(job, months[key], opened.get(key))
        if key in exclusions and stage:
            raise FailClosedError(f"{key} is excluded twice: at {stage} and as deviation-2")
        if key in exclusions:
            stage, reason = "deviation-2", exclusions[key]
        out.append(Row(key, stage, reason))
    if unknown := set(exclusions) - {r.repo for r in out}:
        raise FailClosedError(f"exclusions name {len(unknown)} repo_hid that are not candidates")
    return out


def read_exclusions(path: Path | None) -> dict[str, str]:
    """Deviation-2 exclusions, `repo_hid,reason` (T1 line 130 as A-0001 Change 3 words it)."""
    rows = _read(path, ["repo_hid", "reason"]) if path else []
    if n := sum(not HID.fullmatch(r["repo_hid"]) for r in rows):
        raise FailClosedError(f"exclusions: {n} rows are not keyed by a 64-hex repo_hid")
    _once("exclusions", [r["repo_hid"] for r in rows])
    if n := sum(not REASON.fullmatch(r["reason"]) for r in rows):
        raise FailClosedError(f"exclusions: {n} reasons do not match {REASON.pattern}")
    return {r["repo_hid"]: r["reason"] for r in rows}


def write(rows: Sequence[Row], out: Path) -> None:
    if any(not HID.fullmatch(r.repo) for r in rows):  # A-0001 line 63: repo_hid only
        raise FailClosedError("eligible_repos.csv takes repo_hid only, never an owner or name")
    with out.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows([COLUMNS, *(r.cells() for r in rows)])


def load(path: Path) -> list[Row]:
    with path.open(encoding="utf-8") as handle:
        if (header := handle.readline().rstrip("\r\n")) != ",".join(COLUMNS):
            raise FailClosedError(f"{path.name}: header {header!r} is not {','.join(COLUMNS)}")
    rows = []
    for raw in _read(path, COLUMNS):
        row = Row(raw["repo_hid"], raw["excluded_at"], raw["reason"])
        if (row.stage and row.stage not in STAGES) or raw["step_passed"] != row.cells()[1]:
            raise FailClosedError(f"{row.repo}: stage {row.stage!r} or its step_passed is unknown")
        rows.append(row)
    return rows


def funnel(rows: Sequence[Row]) -> list[str]:
    """The funnel rows and K1 (T1 lines 24-27); the dev count is floor(0.3 n) in integers."""
    left = len(rows)
    lines = [f"step-0 candidates: {left}"]
    if left != T1_CANDIDATES:
        lines.append(f"note: T1 measured {T1_CANDIDATES} candidates at the pin")
    for stage in STAGES:
        removed = sum(r.stage == stage for r in rows)
        left -= removed
        lines.append(f"{stage}: {removed} removed, {left} remain")
    dev = left * 3 // 10
    label = "cancelled" if left < 30 else "underpowered" if left < 100 else "no label"  # noqa: PLR2004
    return [*lines, f"K1: n = {left}, dev {dev}, holdout n_h = {left - dev}; T1 {label}"]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="t1_funnel.py", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    first = sub.add_parser("build", help="write eligible_repos.csv from a D3 export")
    first.add_argument("export", type=Path)
    first.add_argument("--exclusions", type=Path, help="CSV repo_hid,reason (T1 deviation 2)")
    first.add_argument("--out", type=Path, default=OUT)
    again = sub.add_parser("count", help="print the funnel and K1 from eligible_repos.csv")
    again.add_argument("csv", type=Path, nargs="?", default=OUT)
    again.add_argument("--aidev", type=Path, help="the agent mix: refused (module docstring)")
    args = parser.parse_args(argv)
    try:
        if args.command == "count" and args.aidev:
            raise FailClosedError(
                "--aidev: the agent mix matches AIDev names to repo_hid under the export key"
                " (A-0001 Change 3), so run t1_keyed.py agent-mix on the Mac"
            )
        if args.command == "build":
            rows = build(args.export, read_exclusions(args.exclusions))
            write(rows, args.out)
        else:
            rows = load(args.csv)
        print("\n".join(funnel(rows)))
    except (FailClosedError, OSError, ValueError, KeyError) as exc:
        print(f"t1_funnel: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
