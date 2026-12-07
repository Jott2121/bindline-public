"""Regenerate `examples/sample/` byte for byte (`examples/sample/DATA_CARD.md`).

`uv run python -m tools.sample.regenerate [DEST]` writes the ten development plans from
`examples/sample/seeds.txt` with `tools/t6/generate.py`, and copies the pinned T6 cards and rules
beside them. DEST defaults to `examples/sample`; its generated parts are replaced. No other seed
is used, and nothing here reads a secret or the environment.
"""

import shutil
import sys
from pathlib import Path

from tools.t6 import generate

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "examples" / "sample"
SEEDS = (4601, 4606, 4611, 4616, 4621, 4626, 4631, 4636, 4641, 4642)


def regenerate(dest: Path) -> None:
    """Write the sample plans, `cards/` and `rules/` into `dest`, replacing any earlier copy."""
    dest.mkdir(parents=True, exist_ok=True)
    for seed in SEEDS:
        shutil.rmtree(dest / str(seed), ignore_errors=True)
    for name in ("cards", "rules"):
        shutil.rmtree(dest / name, ignore_errors=True)
    scratch = dest / "_generated"  # the generator wants a new folder
    shutil.rmtree(scratch, ignore_errors=True)
    code = generate.main(["--seeds", str(SAMPLE / "seeds.txt"), "--out", str(scratch)])
    if code:
        raise SystemExit(code)
    for folder in scratch.iterdir():
        folder.rename(dest / folder.name)
    scratch.rmdir()
    shutil.copytree(generate.REGISTRY, dest / "cards")
    shutil.copytree(REPO / "tools" / "t6" / "rules", dest / "rules")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    regenerate(Path(args[0]) if args else SAMPLE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
