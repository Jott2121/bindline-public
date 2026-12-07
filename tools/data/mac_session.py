"""Stage 3 of T1 on Jeff's Mac in two parts around the split ADR (A-33; docs/data/mac-session.md).

`part1 --work DIR` runs: `aidev_pin.py verify`, `gh_pull.py status`, `verify` and `derive`, the D3
export and its check, `t1_funnel.py build` (K1), `t1_keyed.py match`, `agent-mix` and
`pull-manifest`. Everything that leaves the Mac lands in DIR/part1: the two files to commit under
`data-manifests/`, `sha256.txt` (the split ADR's three hashes), the export, `funnel.txt`,
`agent_mix.txt` and `steps.txt`. `part2 --work DIR --split-adr PATH`, after that ADR is merged and
pulled, runs the draw, `release-dev` and the dev export into DIR/part2. Each step prints one line;
the first failure stops the part with that step's exit code. `--print` lists the commands, each of
which runs alone. Only the step tools read the data root or a key; this file reads neither.
"""

import argparse
import hashlib
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COMMIT = ("data-manifests/eligible_repos.csv", "data-manifests/github-pull.json")
LOGINS = "data-manifests/agent_logins.txt"


@dataclass(frozen=True)
class Step:
    label: str
    argv: list[str]
    show: slice = slice(-1, None)  # the stdout lines printed, joined by " | "
    save: str = ""  # a file in the part's directory that keeps the whole stdout


def _tool(name: str, *args: str) -> list[str]:
    return [sys.executable, f"tools/data/{name}.py", *args]


def part1(root: str, out: Path, exclusions: str | None) -> list[Step]:
    eligible, export = str(out / COMMIT[0]), str(out / "export-pre")
    build = ["build", export, "--out", eligible]
    if exclusions:
        build += ["--exclusions", str(out / "exclusions.csv")]
    steps = [
        Step("aidev_pin verify", _tool("aidev_pin", "verify", "--data-root", root)),
        Step("gh_pull status", _tool("gh_pull", "--data-root", root, "status"), slice(1, 3)),
        Step("gh_pull verify", _tool("gh_pull", "--data-root", root, "verify")),
        Step("gh_pull derive", _tool("gh_pull", "--data-root", root, "derive")),
        Step(
            "export write", _tool("derived_export", "--data-root", root, "write", "--out", export)
        ),
        Step("export check", _tool("derived_export", "check", export)),
        Step("funnel build (K1)", _tool("t1_funnel", *build), save="funnel.txt"),
        Step("match", _tool("t1_keyed", "--data-root", root, "match", "--eligible", eligible)),
        Step(
            "agent mix",
            _tool("t1_keyed", "--data-root", root, "agent-mix", "--eligible", eligible),
            save="agent_mix.txt",
        ),
        Step(
            "pull manifest",
            _tool("t1_keyed", "--data-root", root, "pull-manifest", "--out", str(out / COMMIT[1])),
        ),
    ]
    if exclusions:
        keyed = [
            "--data-root",
            root,
            "exclusions",
            exclusions,
            "--out",
            str(out / "exclusions.csv"),
        ]
        steps.insert(6, Step("exclusions", _tool("t1_keyed", *keyed)))
    return steps


def part2(root: str, out: Path, adr: str, salt: str | None) -> list[Step]:
    draw = ["--data-root", root, "draw", "--split-adr", adr, *(["--salt", salt] if salt else [])]
    export = str(out / "export-dev")
    return [
        Step("draw", _tool("t1_split", *draw), slice(0, 2), save="draw.txt"),
        Step("release-dev", _tool("t1_split", "--data-root", root, "release-dev"), slice(0, 1)),
        Step(
            "dev export write",
            _tool("derived_export", "--data-root", root, "write", "--dev", "--out", export),
        ),
        Step("dev export check", _tool("derived_export", "check", export)),
    ]


def run(steps: Sequence[Step], out: Path) -> int:
    """Run the steps in order from the clone; print and keep one line each; stop at a failure."""
    log = []
    for n, step in enumerate(steps, 1):
        done = subprocess.run(step.argv, cwd=REPO, capture_output=True, text=True, check=False)  # noqa: S603
        if done.returncode:
            last = (done.stderr.strip().splitlines() or ["no message"])[-1]
            print(f"[{n}/{len(steps)}] FAILED {step.label} (exit {done.returncode}): {last}")
            return done.returncode
        if step.save:
            (out / step.save).write_text(done.stdout, encoding="utf-8")
        line = f"[{n}/{len(steps)}] ok {step.label}: " + " | ".join(
            done.stdout.strip().splitlines()[step.show]
        )
        print(line)
        log.append(line + "\n")
    (out / "steps.txt").write_text("".join(log), encoding="utf-8")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mac_session.py", description=__doc__)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--work", type=Path, required=True, help="outside the clone and data root")
    parser.add_argument("--print", action="store_true", help="list the commands, run nothing")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("part1").add_argument("--exclusions", help="Mac-only repo,reason CSV")
    second = sub.add_parser("part2")
    second.add_argument("--split-adr", required=True, help="repo-relative path, merged and pulled")
    second.add_argument("--salt", help="passed to draw if the prereg-v1 tag cannot verify")
    args = parser.parse_args(argv)
    work = args.work.resolve()
    out = work / args.command
    if args.command == "part1":
        steps = part1(args.data_root, out, args.exclusions)
    else:
        steps = part2(args.data_root, out, args.split_adr, args.salt)
    if args.print:
        print("\n".join(" ".join(s.argv) for s in steps))
        return 0
    if work.is_relative_to(REPO) or out.exists():
        print(f"mac_session: {out} exists, or the work directory is inside the clone")
        return 2
    (out / "data-manifests").mkdir(parents=True)  # part 2 leaves it empty
    code = run(steps, out)
    if code == 0 and args.command == "part1":
        rows = [(out / rel, rel) for rel in COMMIT] + [(REPO / LOGINS, LOGINS)]
        text = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {rel}\n" for p, rel in rows)
        (out / "sha256.txt").write_text(text, encoding="utf-8")
        print(
            f"part1: done; copy {out} to the box. The split ADR quotes sha256.txt:\n{text}", end=""
        )
    elif code == 0:
        print(f"part2: done; copy {out} to the box")
    return code


if __name__ == "__main__":
    sys.exit(main())
