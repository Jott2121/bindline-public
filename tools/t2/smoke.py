"""T2's stage-4 smoke test on the two local models (T2 line 114, K10; T2G-F7 R7; T2G-F8).

For each pinned local model it checks the model file against its pinned SHA-256, starts the pinned
`llama-server`, and runs development item 000 of each family end to end: render, call, parse and
adjudicate, `testgen.mutant` through the sandbox. Line 114: K10 fails if either local model does
not return, within the time-out, an answer the adjudicator can score, or if the adjudicator cannot
run; a wrong answer passes. An unparseable answer is not one the adjudicator can score (R7), and a
time-out or a transport fault returns none. Development items only (line 116).

The receipt (`data-manifests/t2/smoke/<UTC stamp>.json`) holds every answer, outcome, token count
and duration, and the SHA-256 of every file in play. `formal` is true only with `--formal`: it
marks the stage-4 run the lead logs as deciding K10 (#87 merge note); a development or pre-merge
run is a rehearsal and never decides K10. `adjudicator_fault` is true when the sandbox or its
runner faults mid-run: the receipt keeps the records so far and K10 fails. `server_fault` is true
when `local.ServerError` stops the run (the binary or a library off its pin, `/props` naming
another model, build or slot count, or a server that stays busy), and `server_fault_reason`
keeps its message; the receipt keeps the records so far and K10 fails.

Exit 0 is a pass; 1 a K10 fail on an answer the adjudicator cannot score; 3 an adjudicator that
cannot run, before any item (no receipt) or mid-run (a receipt with `adjudicator_fault`), or a
server fault (a receipt with `server_fault`). A traceback (a model file off its pin, a server
that never becomes healthy, or `adjudicate.InterpreterError` when the adjudicator runs on a
Python other than 3.12) is neither, and writes no receipt.

    uv run python tools/t2/smoke.py --models DIR --server PATH [--formal]
"""

import argparse
import csv
import functools
import hashlib
import json
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.t2 import adjudicate, draw, items, local, render, sandbox

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
Chat = Callable[[str, str], local.Call]
HASHED = {
    "system.txt": render.SYSTEM,
    "render.py": HERE / "render.py",
    "adjudicate.py": HERE / "adjudicate.py",
    "runner.py": HERE / "runner.py",
    "sandbox.py": HERE / "sandbox.py",
    "local.py": HERE / "local.py",
    "local-models.json": local.PINS,
    "smoke.py": Path(__file__).resolve(),
}


class PinMismatchError(RuntimeError):
    """A model file does not match its pinned SHA-256 (T2 void 3)."""


def _dev_dir() -> Path:
    return draw.DEV_ROOT / draw.generator_version()[:12]


def dev_item(family: str, position: int) -> bytes:
    """The committed development item at `position` of `family` (positions 0 to 9)."""
    if not 0 <= position < items.DEV_N:
        raise IndexError(position)
    lines = (_dev_dir() / "dev-items.jsonl").read_bytes().split(b"\n")
    return lines[items.FAMILIES.index(family) * items.DEV_N + position]


def listed_sha(family: str, position: int) -> str:
    with (_dev_dir() / "dev-items.csv").open(encoding="utf-8", newline="") as handle:
        rows = {row["item_id"]: row["sha256"] for row in csv.DictReader(handle)}
    return rows[f"{family}:dev:{position:03d}"]


def run_item(family: str, raw: bytes, chat: Chat) -> dict[str, Any]:
    """One item end to end; `scorable` is line 114's "an answer that the adjudicator can score"."""
    item = json.loads(raw)
    call = chat(render.system(), render.user(raw))
    record: dict[str, Any] = {
        "family": family,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "call": call.outcome,
        "answer": call.text,
        "prompt_tokens": call.prompt_tokens,
        "completion_tokens": call.completion_tokens,
        "seconds": round(call.seconds, 1),
        "attempts": call.attempts,
        "finish": call.finish,
    }
    if call.outcome != "answer":
        return {**record, "outcome": call.outcome, "scorable": False}
    if family == "recon.faulted":
        parsed = adjudicate.parse_recon(call.text)
        named = None if isinstance(parsed, adjudicate.Unparseable) else parsed
        outcome = adjudicate.recon_faulted(named, item["reference"])
    else:
        tests = adjudicate.parse_testgen(call.text)
        runs = None
        if not isinstance(tests, adjudicate.Unparseable):
            runs = sandbox.suite_runs(item["original"], item["mutant"], tests)
        outcome = adjudicate.testgen_mutant(runs)
    return {**record, "outcome": outcome, "scorable": outcome != "unparseable"}


def k10(records: Sequence[Mapping[str, Any]]) -> bool:
    """Line 114: every local model returned a scorable answer on every item run."""
    return bool(records) and all(r["scorable"] for r in records)


def check_model(models: Path, pin: Mapping[str, Any]) -> Path:
    """The model file, after checking its SHA-256 against the pin."""
    path: Path = models / str(pin["file"])
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 24), b""):
            digest.update(block)
    if digest.hexdigest() != pin["sha256"]:
        raise PinMismatchError(pin["file"])
    return path


def hashes() -> dict[str, str]:
    out = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in HASHED.items()}
    return {**out, "generator": draw.generator_version()}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="T2 stage-4 smoke test (K10)")
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--port", type=int, default=None, help="default: a free port")
    parser.add_argument(
        "--formal", action="store_true", help="the formal stage-4 run on merged code"
    )
    args = parser.parse_args(argv)
    if not sandbox.available():
        print("the sandbox cannot start here; adjudication cannot run", file=sys.stderr)
        return 3
    pins = local.pins()
    records: list[dict[str, object]] = []
    faulted = stuck = False
    reason: str | None = None
    try:
        for index, pin in enumerate(pins["models"]):
            model = check_model(args.models, pin)
            port = None if args.port is None else args.port + index
            with local.serve(args.server, model, port) as url:
                for family in items.FAMILIES:
                    raw = dev_item(family, 0)
                    record = run_item(family, raw, functools.partial(local.chat, url))
                    records.append({"model": pin["id"], "item_id": f"{family}:dev:000", **record})
    except sandbox.HarnessFaultError:
        faulted = True  # line 114: the adjudicator cannot run, so K10 fails; exit 3
    except local.ServerError as exc:  # a stuck generation, or a server that is not the pin
        faulted = stuck = True  # the receipt keeps the records so far
        reason = str(exc)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    receipt = {
        "adjudicator_fault": faulted and not stuck,
        "server_fault": stuck,
        "server_fault_reason": reason,
        "formal": args.formal,  # a pre-merge or development run never decides K10
        "hashes": hashes(),
        "k10_pass": not faulted and k10(records),
        "records": records,
        "utc": stamp,
    }
    out = ROOT / "data-manifests" / "t2" / "smoke" / f"{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(f"K10 {'pass' if receipt['k10_pass'] else 'FAIL'}: {out.relative_to(ROOT)}")
    return 3 if faulted else 0 if receipt["k10_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
