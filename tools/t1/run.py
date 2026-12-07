"""T1's runner on Jeff's Mac (`docs/t1/adapter-design.md` T1-4; prereg T1 Analysis, void condition).

`run --data-root ROOT --out DIR`, in order:
1. the runner guard: T1's protocol frozen under the newest tag, a clean tree, `uv lock --check`
   (`require_frozen`, exit 3);
2. the unsealing guard (exit 4, before anything under `sealed/` is opened): the SHA-256 of the
   frozen frontier (ADR-0020's recipe) and of `adapter.py`, `rows.py` and `scoring.py`, recomputed
   from the working tree, must equal those in `data-manifests/t1/unsealing.json`; an ADR on
   `main` must quote that file's SHA-256 and the four code hashes (the unsealing record); HEAD
   must be on `origin/main`; the imported T1 and frontier modules must be those files; p_a and
   each view's fallback s, recomputed from `data-manifests/t1/dev/`, must equal the record's,
   and so must its three input pins, against that export's `summary.json`;
   n of the split must be 30 or more (K1: below it T1 is cancelled); the export key must load;
3. `split/assignment.csv`, `split/split.json` and `derived/panel_v1.parquet` must match the
   SHA-256 the record pins (the files the dev aggregates came from), and the split must hold
   n = the committed eligible list's count, ⌊0.3·n⌋ dev and the rest holdout (exit 2);
4. it reads `split/` for the holdout, the holdout rows of `derived/panel_v1.parquet`,
   `sealed/post_window.parquet` and `sealed/t1_stats.parquet` (parquet nulls read as None),
   builds each view with `rows.repos`, scores them with the record's p_a and dev fallback s,
   and writes one aggregates-only receipt to DIR, outside the data root and any git tree: every
   number T1 Reporting asks for that the data gives, `uv.lock`'s SHA-256 and the commit (COMMON
   §2), every input's SHA-256, the bootstrap's seed and resample count, and per repository
   only `repo_hid` (under the export key) with the two models' errors.
   No name, login or month-level holdout outcome. The carry-over share (T1 Sources) is pooled
   over every eligible repository's pre-window counts in `sealed/t1_stats.parquet`.
Exit 0 pass, 1 fail, 2 bad input or any error, 3 protocol not frozen, 4 refused or cancelled.
"""

import argparse
import csv
import hashlib
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

if not __package__:  # run as `python tools/t1/run.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bindline.frontier import model
from bindline.prereg.guard import require_frozen
from bindline.prereg.manifest import git
from bindline.t1 import adapter, rows, scoring
from tools.data import derived_export
from tools.t3 import grid

REPO = Path(__file__).resolve().parents[2]
RECORD = Path("data-manifests/t1/unsealing.json")
HASHED = ("src/bindline/t1/adapter.py", "src/bindline/t1/rows.py", "src/bindline/t1/scoring.py")
TABLES = ("derived/panel_v1.parquet", "sealed/post_window.parquet", "sealed/t1_stats.parquet")
CANCELLED, UNDERPOWERED = 30, 100  # T1 Threshold (K1): below 30 cancelled, 30 to 99 labelled
ELIGIBLE, DEV = Path("data-manifests/eligible_repos.csv"), Path("data-manifests/t1/dev")
PINNED = ("split/assignment.csv", "split/split.json", "derived/panel_v1.parquet")
BOOTSTRAP = {"seed": scoring.SEED, "resamples": scoring.RESAMPLES,
             "interval": "percentiles 2.5 and 97.5, linear"}  # COMMON §2  # fmt: skip


def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def code_hashes(root: Path) -> dict[str, str]:
    """The frontier by ADR-0020's recipe, then T1's field adapter and scoring module per file."""
    files = {p: _sha((root / p).read_bytes()) for p in HASHED}
    return {"frontier": grid.frontier_hash(root)} | files


def imported_hashes() -> dict[str, str]:
    """`code_hashes` of the modules this process imported, which are the ones that run."""
    files = {p: _sha(Path(str(m.__file__)).read_bytes())
             for p, m in zip(HASHED, (adapter, rows, scoring), strict=True)}  # fmt: skip
    lines = "".join(f"{_sha(f.read_bytes())}  src/bindline/frontier/{f.name}\n"
                    for f in sorted(Path(str(model.__file__)).parent.glob("*.py")))  # fmt: skip
    return {"frontier": _sha(lines.encode())} | files


def dev_values(root: Path) -> dict[str, Any]:
    """p_a and each view's fallback s from the committed dev files (T1-2 item 4)."""
    from tools.t1 import dev  # noqa: PLC0415 - dev imports this module

    pre, post, stats = dev.load(root / DEV)
    return dev.record_values(pre, post, stats)


def _refuse(why: str) -> None:
    print(f"T1 refused: {why}; sealed/ was not opened", file=sys.stderr)
    raise SystemExit(4)


def require_unsealed(root: Path) -> tuple[dict[str, Any], str, str]:
    """(record, its SHA-256, the quoting ADR): the module docstring's step 2."""
    path = root / RECORD
    if not path.is_file():
        _refuse(f"{RECORD} is missing")
    blob = path.read_bytes()
    record, digest = json.loads(blob), _sha(blob)
    if record.get("hashes") != code_hashes(root):
        _refuse("the frontier, adapter or scoring code differs from the unsealing record")
    if imported_hashes() != record["hashes"]:
        _refuse("the imported T1 or frontier code is not the hashed working tree")
    derived = dev_values(root)  # dev.load checks MANIFEST.sha256, summary.json included
    exported = json.loads((root / DEV / "summary.json").read_text(encoding="utf-8"))
    if record.get("inputs_sha256") != {r: exported["inputs_sha256"][r] for r in PINNED}:
        _refuse(f"the record does not pin {', '.join(PINNED)} as the dev export's summary.json")
    if (record.get("p_a"), record.get("fallback_s_hours")) != (
        derived["p_a"], derived["fallback_s_hours"]):  # fmt: skip
        _refuse("p_a or a fallback s differs from the committed dev files")
    needed = [digest, *record["hashes"].values()]
    quoting = [p for p in sorted((root / "docs" / "adr").glob("*.md"))
               if all(h in p.read_text(encoding="utf-8") for h in needed)]  # fmt: skip
    if not quoting:
        _refuse(f"no ADR quotes {RECORD}'s SHA-256 {digest} and the four code hashes")
    if git(root, "merge-base", "--is-ancestor", "HEAD", "origin/main").returncode != 0:
        _refuse("HEAD is not on origin/main (fetch it first)")
    return record, digest, quoting[0].relative_to(root).as_posix()


def eligible_count(root: Path) -> int:
    """n: the committed eligible list's repositories that passed every step (ADR-0017)."""
    with (root / ELIGIBLE).open(newline="", encoding="utf-8") as handle:
        return sum(not r["excluded_at"] for r in csv.DictReader(handle))


def holdout(data_root: Path, root: Path, pins: dict[str, str]) -> tuple[list[str], dict[str, Any]]:
    """The holdout's AIDev names and split.json: the pinned split of the eligible list."""
    split = (data_root / "split" / "split.json").read_bytes()
    blob = (data_root / "split" / "assignment.csv").read_bytes()
    for rel, data in (("split/assignment.csv", blob), ("split/split.json", split)):
        if _sha(data) != pins[rel]:
            raise ValueError(f"{rel} is not the split the unsealing record pins")
    summary = json.loads(split)
    if _sha(blob) != summary["assignment_sha256"]:
        raise ValueError("split/assignment.csv does not match split/split.json")
    sides = csv.DictReader(blob.decode("utf-8").splitlines())
    keys = sorted(r["repo"] for r in sides if r["side"] == "holdout")
    n = eligible_count(root)
    dev = n * 3 // 10  # T1 Data: the first ⌊0.3·n⌋ are dev
    counts = (summary["n"], summary["dev"], summary["holdout"], len(keys))
    if counts != (n, dev, n - dev, n - dev):
        raise ValueError(f"split/ is not the eligible list's n = {n}: {dev} dev, rest holdout")
    if not keys:
        raise ValueError("the holdout is empty")
    return keys, summary


def read(
    data_root: Path, keys: Sequence[str], pins: dict[str, str]
) -> tuple[list[dict[str, Any]], ...]:
    """The holdout rows of the three tables; a read returning any other repository refuses."""
    if _sha((data_root / TABLES[0]).read_bytes()) != pins[TABLES[0]]:
        raise ValueError(f"{TABLES[0]} is not the panel the unsealing record pins")
    out = []
    for rel in TABLES:
        found = pq.read_table(data_root / rel, filters=[("repo_key", "in", list(keys))]).to_pylist()
        if {r["repo_key"] for r in found} != set(keys):
            raise ValueError(f"{rel} does not hold exactly the holdout repositories")
        out.append(found)
    return tuple(out)


def receipt(result: dict[str, Any], record: dict[str, Any], keys: Sequence[str],
            key: bytes) -> dict[str, Any]:  # fmt: skip
    """T1 Reporting's numbers; per repository only repo_hid and the four errors (Fable, #126)."""
    views = {name: {m: out[m] for m in ("y1", "y2", "rel_y1", "rel_y2", "fallback_repositories")}
             for name, out in result["views"].items()}  # fmt: skip
    errors = result["views"]["primary"]["errors"]
    per_repository = sorted(
        ({"repo_hid": derived_export.repo_hid(key, k), "frontier_y1": errors[k].frontier1,
          "additive_y1": errors[k].additive1, "frontier_y2": errors[k].frontier2,
          "additive_y2": errors[k].additive2} for k in keys),
        key=lambda row: row["repo_hid"])  # fmt: skip
    return {"passed": result["passed"], "views": views,
            "reviewer_only_null": result["reviewer_only_null"],
            "capacity_proxy_not_excluded": result["capacity_proxy_not_excluded"],
            "p_a": record["p_a"], "fallback_s_hours": record["fallback_s_hours"],
            "a1": "not computed by this run", "per_repository": per_repository}  # fmt: skip


def run(data_root: Path, out: Path, root: Path = REPO) -> int:
    tag = require_frozen("T1", root)
    record, digest, adr = require_unsealed(root)
    keys, split = holdout(data_root, root, record["inputs_sha256"])
    if split["n"] < CANCELLED:
        _refuse(f"n = {split['n']} < {CANCELLED}: T1 is cancelled (K1)")
    key = derived_export.export_key()  # before anything sealed is opened
    pre, post, stats = read(data_root, keys, record["inputs_sha256"])
    views: dict[str, tuple[Sequence[scoring.Repo], float, float]] = {
        view: (rows.repos(pre, post, stats, view, key="repo_key"), record["p_a"],
               record["fallback_s_hours"][view]) for view in rows.VIEWS}  # fmt: skip
    result = scoring.score(views)
    every = pq.read_table(data_root / TABLES[2], columns=["carry_merged", "carry_from_extra"])
    carried, merged = (sum(every.column(c).to_pylist()) for c in ("carry_from_extra",
                                                                   "carry_merged"))  # fmt: skip
    body = receipt(result, record, keys, key)
    body |= {
        "test": "T1", "tag": tag,
        "commit": git(root, "rev-parse", "HEAD").stdout.decode().strip(),
        "created_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "unsealing_record_sha256": digest, "unsealing_adr": adr, "hashes": record["hashes"],
        "n": split["n"], "dev": split["dev"], "holdout": split["holdout"], "n_h": len(keys),
        "underpowered": split["n"] < UNDERPOWERED, "funnel_and_agent_mix": "ADR-0017",
        "carry_over": {"share": carried / merged if merged else None, "merged": merged,
                       "from_extra_month": carried, "repositories": every.num_rows,
                       "scope": "every eligible repository"},
        "uv_lock_sha256": _sha((root / "uv.lock").read_bytes()), "bootstrap": BOOTSTRAP,
        "inputs_sha256": {rel: _sha((data_root / rel).read_bytes())
                          for rel in (*PINNED[:2], *TABLES)},
    }  # fmt: skip
    out.mkdir(parents=True, exist_ok=False)
    path = out / "t1-receipt.json"
    path.write_text(json.dumps(body, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    verdict = "PASS" if body["passed"] else "FAIL"
    print(f"T1 {verdict}: {path} sha256 {_sha(path.read_bytes())}")
    return 0 if body["passed"] else 1


def main(argv: Sequence[str] | None = None, root: Path = REPO) -> int:
    parser = argparse.ArgumentParser(prog="run.py", description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    data_root, out = args.data_root.resolve(), args.out.resolve()
    inside = out.is_relative_to(data_root) or out.is_relative_to(root)
    if out.exists() or inside or derived_export._git_tree(out.parent) is not None:
        print("T1: --out must be a new directory outside the data root and any git tree",
              file=sys.stderr)  # fmt: skip
        return 2
    try:
        return run(data_root, out, root)
    except OSError as exc:  # its path can name a repository's file: print the type only
        print(f"T1: {type(exc).__name__} reading an input", file=sys.stderr)
    except (ValueError, KeyError, derived_export.FailClosedError) as exc:
        print(f"T1: {type(exc).__name__}: {exc}", file=sys.stderr)
    except Exception as exc:  # noqa: BLE001 - any other error is exit 2, never FAIL's exit 1
        print(f"T1: {type(exc).__name__} during the run", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
