"""T6(i) run: generate, gate and score one committed seed list (`docs/t6/t6i-generator-design.md`,
Part 4; `prereg/T6-gate-acceptance-and-adversarial.md`).

    uv run --locked python -m tools.t6.run --seeds tools/t6/seeds/run-K.txt --work DIR \
        --ci-log CI.log --ci-run URL

The first call is COMMON §2's runner guard, `require_frozen("T6", ROOT)`, which exits 3 on any
problem. The run then refuses (exit 4), before it gates any plan:
- a seed list that is not committed and unchanged, is not run k's block 7000 + 100k + j for j
  1-50 with k 1-9, or repeats a seed of any earlier receipt, complete or not;
- uncommitted changes to tracked files, or untracked or ignored files under `src`, `tools/t6` or
  `data-manifests/t6`, so the commit it records is the code that ran;
- a CI log that does not name exactly one checked-out commit equal to HEAD, or is of a pull
  request merge ref (cite a `workflow_dispatch` run);
- a generator bug on any seed: every plan is built before any is gated.

Each plan goes through `bindline check` into its own empty `--out` under `--work`, and is scored
by the frozen definitions (`score`). The four invariants are read from the CI log of the commit
under test (step "Gate invariants: example counts (T6)"), never from a local run. The receipt,
`data-manifests/t6/t6i/<utc>.json`, is first written with `"complete": false` before the first
plan is gated, so a run that dies (a crash, an interrupt, a kill) still uses its block; at the
end it is overwritten with the results. It hashes the seed list, the rules folder, the registry,
the invariant mapping and every plan, truth file and gate output, and the CI log itself is
copied beside it as `<utc>.ci.log`. Exit 0 on a pass, 1 on a fail.
"""

import argparse
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from tools.t6 import generate

ROOT = Path(__file__).resolve().parents[2]
T6 = ROOT / "tools" / "t6"
RECEIPTS = ROOT / "data-manifests" / "t6" / "t6i"
MAPPING = ROOT / "docs" / "gate" / "invariants.md"
BASE, RUNS, PLANS, MIN_EXAMPLES = 7000, 9, 50, 200  # T6 Data; T6 Threshold (PROPOSAL)
ACTION = {0: "PASS", 10: "FLAG", 20: "BLOCK", 30: "REFUSE"}
KEYS = ("bu", "region", "work_stream", "job_family", "quarter")
CODE = ("src", "tools/t6", "data-manifests/t6")  # what the run reads, besides the lock file
FOUR = ("(i)", "(iii)", "(vii)", "(viii)")  # T6 Threshold's invariants
STEP = "--hypothesis-show-statistics"  # in the command of CI's "Gate invariants" step only
CRASH = -1  # the gate raised instead of exiting
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT\S*Z ?")  # the time CI writes before each log line
Result = dict[str, Any]  # one plan's score
RunGate = Callable[[list[str]], tuple[int, str]]


class RefusedError(Exception):
    """A run that must not start (exit 4)."""


def check_seeds(seeds: Sequence[int], earlier: Iterable[int], base: int = BASE) -> int:
    """Run k for a seed list that is exactly run k's block and repeats no earlier seed; else
    `RefusedError`. Tests pass a development `base`, never the frozen one (design, Tests)."""
    if len(seeds) != PLANS or len(set(seeds)) != PLANS:
        raise RefusedError(f"a seed list has {PLANS} distinct seeds")
    k = (seeds[0] - base) // 100
    if not 1 <= k <= RUNS or list(seeds) != [base + 100 * k + j for j in range(1, PLANS + 1)]:
        raise RefusedError(f"seeds must be {base} + 100k + j for j 1-{PLANS}, k 1-{RUNS}, in order")
    if repeated := sorted(set(seeds) & set(earlier)):
        raise RefusedError(f"seeds {repeated[0]}..{repeated[-1]} appeared in an earlier run")
    return k


def earlier_seeds(folder: Path = RECEIPTS) -> set[int]:
    return {s for p in sorted(folder.glob("*.json"))
            for s in json.loads(p.read_text("utf-8"))["seeds"]}  # fmt: skip


def counts(log: str, test_ids: Iterable[str]) -> dict[str, int]:
    """Each test's passing examples in the CI log's Hypothesis statistics; 0 when it did not run
    or any phase failed. CI prefixes lines with a timestamp, so matches are not anchored."""
    step = log.find(STEP)
    log = log[step:] if step >= 0 else ""  # the T6 step's output only (Fable #205 m-3)
    out = {}
    for test_id in test_ids:
        start = log.find(f"{test_id}:")
        rest = log[start + len(test_id) + 1 :] if start >= 0 else ""
        block = statistics(rest)
        phases = re.findall(r"(\d+) passing, (\d+) failing", block)
        out[test_id] = 0 if not phases or any(int(f) for _p, f in phases) else \
            max(int(p) for p, _f in phases)  # fmt: skip
    return out


def statistics(rest: str) -> str:
    """One test's block: the lines after its header, up to the first that is neither blank nor
    indented (the next test, pytest's summary line or the next step; Fable #208 minor 5)."""
    lines = rest.split("\n")
    for n, text in enumerate(lines[1:], 1):
        body = STAMP.sub("", text, count=1)
        if body.strip() and not body[0].isspace():
            return "\n".join(lines[:n])
    return rest


def invariants(mapping: str) -> dict[str, str]:
    """The four frozen invariants' test ids from the committed mapping (T6 Threshold), each in
    exactly one row; anything else is `RefusedError`, so a dropped invariant cannot read green."""
    rows = re.findall(r"^\| \((i|iii|vii|viii)\) (.*)\| `([^`]+)` \|$", mapping, re.MULTILINE)
    named = [(f"({n})", tid) for n, text, tid in rows if "with reviewer pools" not in text]
    if sorted(n for n, _t in named) != sorted(FOUR):
        raise RefusedError(f"the invariant mapping must name {', '.join(FOUR)} once each")
    return dict(named)


def ci_commit(log: str) -> str:
    """The commit a CI job log tested: the SHA checkout reports after `git log -1 --format=%H`.
    A pull request's merge ref is refused: T6 cites a `workflow_dispatch` run on the exact
    commit (Fable #205 B-3). actions/checkout v4.1 and older print the SHA in quotes, so their
    logs are refused: it fails closed (the repository pins v7.0.1)."""
    if "refs/remotes/pull/" in log:
        raise RefusedError("the CI log is of a pull request merge ref; cite a workflow_dispatch "
                           "run on the commit under test")  # fmt: skip
    lines = log.splitlines()
    found = {m.group(1) for i, text in enumerate(lines[:-1]) if "git log -1 --format=" in text
             and (m := re.search(r"\b([0-9a-f]{40})\s*$", lines[i + 1]))}  # fmt: skip
    if len(found) != 1:
        raise RefusedError("the CI log does not name exactly one checked-out commit")
    return found.pop()


def score(truth: Result, code: int, said: str, lines: list[dict[str, str]]) -> Result:
    """One plan, by the frozen definitions: the catch, false blocks and false flags."""
    planted = {tuple(p) for p in truth["planted"]}
    cited = [(r["severity"], tuple(r[k] for k in KEYS)) for r in lines]
    expected = truth["expected"]
    if expected == "REFUSE":
        caught = code == 30 and any(f"REFUSE line {n} column claim_owner" in said  # noqa: PLR2004
                                    for n in truth["lines"])  # fmt: skip
    else:
        caught = (
            expected != "PASS"
            and code != CRASH
            and any(s == expected and k in planted for s, k in cited)
        )  # a crash is never a catch (m-6)
    clean = expected == "PASS"
    blocks = [list(k) for s, k in cited if s == "BLOCK" and (clean or k not in planted)]
    action = "crash" if code == CRASH else ACTION.get(code, f"exit {code}")
    if clean and (code not in (0, 10, 20) or (not cited and code != 0)):
        blocks.append([f"whole plan: {action}"])  # a clean plan must pass (Fable #205 B-1)
    flags = [list(k) for s, k in cited if s == "FLAG" and clean]
    return {"seed": truth["seed"], "class": truth["class"], "expected": expected,
            "action": action, "caught": caught,
            "false_blocks": blocks, "false_flags": flags}  # fmt: skip


class GateCrashError(Exception):
    """The gate raised; `said` holds what it printed before it did (Fable #205 m-10)."""

    def __init__(self, said: str, exc: BaseException) -> None:
        self.said = said
        super().__init__(f"{type(exc).__name__}: {exc}")


def gate(args: list[str]) -> tuple[int, str]:
    """`bindline check` in process, with its console output."""
    from bindline.cli import main  # noqa: PLC0415 - after the guard

    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            code = main(args)
    except (Exception, SystemExit) as exc:
        raise GateCrashError(said.getvalue(), exc) from exc
    return code, said.getvalue()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def folder_hashes(folder: Path) -> dict[str, str]:
    files = (p for p in sorted(folder.rglob("*")) if p.is_file())
    return {p.relative_to(folder).as_posix(): sha(p) for p in files if "__pycache__" not in p.parts}


def build_all(seeds: Sequence[int], work: Path) -> dict[int, Result]:
    """Every plan and truth file, written before any is gated, so a generator bug stops the
    run before it uses a seed (Fable #205 B-2); `GeneratorBugError` is a refusal."""
    built = {}
    for seed in seeds:
        try:
            plan, truth = generate.build(seed)
        except generate.GeneratorBugError as exc:
            raise RefusedError(str(exc)) from None
        folder = work / str(seed)
        folder.mkdir(parents=True)
        (folder / "plan.csv").write_bytes(plan)
        (folder / "truth.json").write_bytes(truth)
        built[seed] = json.loads(truth)
    return built


def run_plans(
    seeds: Sequence[int], work: Path, run_gate: RunGate, built: dict[int, Result] | None = None
) -> tuple[list[Result], dict[str, dict[str, str]]]:
    """Gate and score each built plan; a gate crash is scored as one, never fatal."""
    built = build_all(seeds, work) if built is None else built
    results, hashes = [], {}
    for seed in seeds:
        folder, truth = work / str(seed), built[seed]
        out = folder / "out"
        args = ["check", str(folder / "plan.csv"), "--cards", str(T6 / "registry"), "--rules",
                str(T6 / "rules"), "--as-of", generate.AS_OF, "--out", str(out)]  # fmt: skip
        try:
            code, said = run_gate(args)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 - a crash is scored, never fatal (B-2)
            before = exc.said if isinstance(exc, GateCrashError) else ""
            if before and not before.endswith("\n"):
                before += "\n"  # never joined onto the crash line (Fable #208 minor 6)
            code, said = CRASH, f"{before}crash: {type(exc).__name__}: {exc}\n"
        (folder / "console.txt").write_text(said, encoding="utf-8")
        lines = []
        if code != 30 and (out / "blocked_claims.csv").is_file():  # noqa: PLR2004
            with (out / "blocked_claims.csv").open(encoding="utf-8") as f:
                lines = list(csv.DictReader(f))
        results.append(score(truth, code, said, lines))
        hashes[str(seed)] = folder_hashes(folder)
    return results, hashes


def summary(results: list[Result], ci: dict[str, int]) -> Result:
    per_class = {str(k): sum(r["caught"] for r in results if r["class"] == k) for k in range(1, 9)}
    blocks = [{"seed": r["seed"], "cells": r["false_blocks"]} for r in results if r["false_blocks"]]
    flags = [{"seed": r["seed"], "cells": r["false_flags"]} for r in results if r["false_flags"]]
    actions = {str(k): [r["action"] for r in results if r["class"] == k] for k in range(9)}
    caught = sum(per_class.values())
    green = bool(ci) and all(n >= MIN_EXAMPLES for n in ci.values())
    return {"caught": caught, "caught_per_class": per_class, "actions_per_class": actions,
            "false_blocks": blocks,
            "false_flags": flags, "invariants_green": green,
            "passed": caught == 40 and not blocks and not flags and green}  # noqa: PLR2004  # fmt: skip


def _git(*args: str) -> str:
    from bindline.prereg.manifest import git  # noqa: PLC0415 - after the guard

    result = git(ROOT, *args)
    if result.returncode != 0:
        raise RefusedError(f"git {args[0]} failed")
    return str(result.stdout.decode().strip())


def write_new(path: Path, text: str) -> None:
    """`text` at `path` only if no file is there, whole or not at all: a temp file in the same
    folder is linked to `path`, which fails if `path` exists, then removed (Fable #208 minor 1)."""
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path: Path, data: Result, *, new: bool = False) -> None:
    """`data` at `path`; with `new`, only if no file is there (Fable #205 minor 2)."""
    if new:
        write_new(path, json.dumps(data, indent=2, sort_keys=True) + "\n")
        return
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def preflight(seeds_path: Path, work: Path, base: int = BASE) -> tuple[list[int], int, str]:
    """The seed list, run k and the commit, or `RefusedError` (exit 4)."""
    _git("ls-files", "--error-unmatch", relative(seeds_path))
    if _git("status", "--porcelain", "--untracked-files=no"):
        raise RefusedError("tracked files have uncommitted changes")
    found = _git("status", "--porcelain", "--ignored", "--untracked-files=all", "--", *CODE)
    extra = [line for line in found.splitlines() if "__pycache__/" not in line]
    if extra:  # the gate's globs would load an untracked rules file or card (B-4)
        raise RefusedError(f"untracked or ignored files under {', '.join(CODE)}: {extra[0]}; an "
                           "incomplete receipt is committed, never deleted; a .ci.log with no "
                           ".json is from a run refused before its receipt was written, which "
                           "used no seed: commit it too, then run again")  # fmt: skip
    seeds = [int(s) for s in seeds_path.read_text("utf-8").split()]
    k = check_seeds(seeds, earlier_seeds(), base)
    if work.exists() and any(work.iterdir()):
        raise RefusedError(f"--work {work} is not empty")
    return seeds, k, _git("rev-parse", "HEAD")


def main(argv: list[str] | None = None, run_gate: RunGate = gate) -> int:
    from bindline.prereg.guard import require_frozen  # noqa: PLC0415 - first call of the run

    tag = require_frozen("T6", ROOT)
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--seeds", type=Path, required=True, help="the committed seed list")
    parser.add_argument("--work", type=Path, required=True, help="an empty or new folder")
    parser.add_argument("--ci-log", type=Path, required=True, help="the CI job log, as saved")
    parser.add_argument("--ci-run", required=True, help="the CI job's URL")
    args = parser.parse_args(argv)
    try:
        seeds, k, commit = preflight(args.seeds, args.work)
        log = args.ci_log.read_text("utf-8")
        if ci_commit(log) != commit:
            raise RefusedError("the CI log tested another commit")
        ids = invariants(MAPPING.read_text("utf-8"))
        ci = counts(log, ids.values())
        built = build_all(seeds, args.work)
    except (RefusedError, OSError, ValueError, KeyError, TypeError) as exc:  # m-1
        sys.stdout.write(f"T6(i) refused: {exc}\n")
        return 4
    utc = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    path, copy = RECEIPTS / f"{utc}.json", RECEIPTS / f"{utc}.ci.log"
    started = {"test": "T6(i)", "tag": tag, "run": k, "commit": commit, "seeds": seeds,
               "utc": utc, "complete": False, "passed": False}  # fmt: skip
    try:
        RECEIPTS.mkdir(parents=True, exist_ok=True)
        write_new(copy, log)  # the CI log is in the receipt (T6 Threshold)
        write_json(path, started, new=True)  # the last act before the first gate call (B-2)
    except OSError as exc:
        sys.stdout.write(f"T6(i) refused: cannot write the receipt ({exc})\n")
        return 4
    results, hashes = run_plans(seeds, args.work, run_gate, built)
    receipt = started | {
               "uv_lock_sha256": sha(ROOT / "uv.lock"),
               "seeds": seeds, "seed_list": {"path": relative(args.seeds),
                                             "sha256": sha(args.seeds)},
               "rules": folder_hashes(T6 / "rules"), "registry": folder_hashes(T6 / "registry"),
               "generator_sha256": sha(T6 / "generate.py"), "invariant_mapping_sha256":
               sha(MAPPING), "invariants": ids, "ci": {"run": args.ci_run, "log": relative(copy),
               "log_sha256": sha(copy), "commit": commit, "examples": ci}, "plans": hashes,
               "results": results, "utc": utc}  # fmt: skip
    receipt |= summary(results, ci)
    receipt["complete"] = True
    write_json(path, receipt)
    sys.stdout.write(f"T6(i) {'pass' if receipt['passed'] else 'FAIL'} "
                     f"({receipt['caught']}/40): {path}\n")  # fmt: skip
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
