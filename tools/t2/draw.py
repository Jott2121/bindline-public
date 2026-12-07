"""T2's development set, drawn and listed (T2 lines 37-39; T2G-F4, F5; Fable n-2).

`write_dev` draws each family's 10 development items at seed `20261026` (line 38) and writes them
under `<root>/<version>/`, where `<version>` is the first 12 hex digits of the generator's SHA-256
(`generator_version`, over the four generator modules' code, docstrings and comments left out):
- `dev-items.jsonl`: each item's generator output bytes, one per line, `recon.faulted` first, in
  position order (T2G-F4);
- `dev-items.csv`: the listing, header `item_id,draw,sha256,replaced_draws`, in the same order;
- `generator.json`: the version, each module's code SHA-256 (as for the version), the seed
  and the count.

Every generator version's development set is committed, since each was used in prompt and harness
work (void 2), and line 38 compares a scored item against their union (`all_dev_items`; n-2).
The scored draw is not built here: `items.draws` still refuses seed `20261105`.

    uv run python tools/t2/draw.py dev
"""

import ast
import hashlib
import io
import json
import sys
from collections.abc import Sequence
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.t2 import items, recon, testgen

HERE = Path(__file__).resolve().parent
GENERATOR_FILES = tuple(
    HERE / name for name in ("items.py", "recon.py", "templates.py", "testgen.py")
)
DEV_ROOT = HERE.parents[1] / "data-manifests" / "t2" / "dev"
DRAWS = ((items.FAMILIES[0], recon.draw), (items.FAMILIES[1], testgen.draw))


def _code(source: str) -> str:
    """The module's syntax tree without docstrings, as `ast.dump` prints it (no comments)."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef) and body:
            first = body[0]
            value = first.value if isinstance(first, ast.Expr) else None
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return ast.dump(tree)


def generator_version(files: Sequence[Path] = GENERATOR_FILES) -> str:
    """SHA-256 over each module's name and code, in the order given; edits to docstrings and
    comments, which cannot change an item, do not change the version."""
    digest = hashlib.sha256()
    for path in files:
        code = _code(path.read_text(encoding="utf-8"))
        digest.update(path.name.encode() + b"\0" + code.encode() + b"\0")
    return digest.hexdigest()


def write_dev(root: Path, seed: int = items.DEV_SEED) -> Path:
    """Draw both families' development sets at `seed` and write them under `root`."""
    drawn = [(family, items.draw_items(draw, seed, items.DEV_N)) for family, draw in DRAWS]
    version = generator_version()
    out = root / version[:12]
    out.mkdir(parents=True, exist_ok=True)
    lines = io.StringIO()
    lines.write("item_id,draw,sha256,replaced_draws\n")
    blob = bytearray()
    for family, family_items in drawn:
        for position, item in enumerate(family_items):
            blob += item + b"\n"
            sha = hashlib.sha256(item).hexdigest()
            lines.write(f"{family}:dev:{position:03d},{position},{sha},\n")
    (out / "dev-items.jsonl").write_bytes(bytes(blob))
    (out / "dev-items.csv").write_bytes(lines.getvalue().encode("utf-8"))
    files = {
        path.name: hashlib.sha256(_code(path.read_text(encoding="utf-8")).encode()).hexdigest()
        for path in GENERATOR_FILES
    }
    meta = {"version": version, "files": files, "seed": seed, "n": items.DEV_N}
    (out / "generator.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return out


def all_dev_items(root: Path = DEV_ROOT) -> set[bytes]:
    """Every development item of every generator version under `root` (line 38's comparison)."""
    union: set[bytes] = set()
    for path in sorted(root.glob("*/dev-items.jsonl")):
        union.update(line for line in path.read_bytes().split(b"\n") if line)
    return union


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args != ["dev"]:
        print("usage: draw.py dev", file=sys.stderr)
        return 2
    print(write_dev(DEV_ROOT).relative_to(HERE.parents[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
