"""ADR-0003's import check (no learned component in the gate; ADR-0038 item 2), IDs A3-01..A3-04.

Every module under `src/bindline/gate/` and `src/bindline/cards/`, the CLI (`src/bindline/cli.py`),
every package `__init__` above them, and every `bindline` module they import, transitively (the
CLI reaches `bindline.view`), may import only the allowlist below:
the standard-library modules the gate uses today, pydantic, and bindline itself. The model
adapter (`tools.models`), T2's backends, the network, subprocesses and ML libraries are named
as denied as well, so a widened allowlist cannot let them in unseen. A call of `__import__`,
`import_module`, `exec` or `eval` is refused too, since a static check cannot see what it loads.
"""

import ast
import shutil
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
ROOTS = ("bindline/gate", "bindline/cards")
ALLOWED = frozenset({
    "argparse", "sys",  # the `bindline` subcommands' arguments and output streams
    "collections", "contextlib", "dataclasses", "typing",  # language support
    "csv", "io", "json", "tomllib", "zipfile", "zlib", "xml",  # reading plans, cards, workbooks
    "datetime", "decimal", "math", "re",  # expiry dates, exact shares, pattern checks
    "hashlib",  # receipt and card hashes
    "html",  # escaping the headline report (html.escape), not an HTTP client
    "pathlib",  # local plain files only
    "importlib",  # `bindline.__init__` reads its own version (importlib.metadata only)
    "pydantic",  # the card model
    "bindline",
})  # fmt: skip
DENIED = frozenset({
    "tools",  # tools.models (the model adapter) and tools.t2 (its backends)
    "socket", "ssl", "http", "urllib", "requests", "httpx", "aiohttp", "ftplib", "smtplib",
    "xmlrpc", "subprocess", "multiprocessing",
    "torch", "sklearn", "numpy", "scipy", "pandas", "tensorflow", "jax", "transformers",
    "onnxruntime", "llama_cpp", "anthropic", "openai",
})  # fmt: skip
IMPORTLIB = ("importlib.metadata", "importlib.metadata.version")  # the one importlib use allowed
DYNAMIC = frozenset({"__import__", "import_module", "exec", "eval"})  # loads a static check misses


def _file(src: Path, module: str) -> Path | None:
    base = src.joinpath(*module.split("."))
    for path in (base.with_suffix(".py"), base / "__init__.py"):
        if path.is_file():
            return path
    return None


def _imports(tree: ast.AST) -> list[str]:
    names = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level or node.module is None:
                names.append(".relative")  # banned by ruff (TID252); refused here too
                continue
            names += [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
    return names


def imported(src: Path) -> dict[str, set[str]]:
    """Every module name the gate's code imports, each with the files that import it."""
    queue = [p for root in ROOTS for p in sorted((src / root).rglob("*.py"))]
    queue += [src / "bindline" / "__init__.py", src / "bindline" / "cli.py"]
    seen: set[Path] = set()
    found: dict[str, set[str]] = {}
    while queue:
        path = queue.pop()
        if path in seen:
            continue
        seen.add(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        where = str(path.relative_to(src))
        for name in _imports(tree):
            found.setdefault(name, set()).add(where)
            parts = name.split(".")
            for depth in range(1, len(parts) + 1):  # the module and each package above it
                if parts[0] == "bindline" and (hit := _file(src, ".".join(parts[:depth]))):
                    queue.append(hit)
        for node in ast.walk(tree):
            called = node.func if isinstance(node, ast.Call) else None
            label = getattr(called, "id", None) or getattr(called, "attr", None)
            if label in DYNAMIC:
                found.setdefault(f"<dynamic {label}>", set()).add(where)
    return found


def violations(src: Path) -> list[str]:
    out = []
    for name, files in sorted(imported(src).items()):
        top = name.split(".")[0]
        if top in DENIED or top not in ALLOWED:
            out.append(f"{name} in {sorted(files)}")
        elif top == "importlib" and name not in IMPORTLIB:
            out.append(f"{name} in {sorted(files)} (only importlib.metadata is allowed)")
    return out


def test_a3_01_the_gate_imports_only_the_allowlist() -> None:
    assert violations(SRC) == []
    found = {name.split(".")[0] for name in imported(SRC)}
    assert found == ALLOWED  # every entry is used today; an unused one is removed, not kept


def test_a3_02_the_lists_are_disjoint_and_the_ml_libraries_are_absent() -> None:
    assert not ALLOWED & DENIED
    assert {"tools", "subprocess", "socket", "urllib", "http", "ssl"} <= DENIED
    assert {"torch", "sklearn", "numpy"} <= DENIED


def test_a3_03_a_planted_import_fails_the_check(tmp_path: Path) -> None:
    """The check's own mutants: each planted line in a copy of the source must be caught."""
    plants = {
        "bindline/gate/checks.py": "import subprocess\n",
        "bindline/cards/text.py": "from tools.models import FakeModel\n",
        "bindline/frontier/model.py": "import numpy\n",  # reached only through gate/adapter.py
        "bindline/gate/plan.py": "import os\n",  # not denied by name, but not allowed either
        "bindline/gate/run.py": "x = __import__('socket')\n",
        "bindline/__init__.py": "from importlib import import_module\n",
        "bindline/gate/headline.py": "from . import plan\n",  # relative: refused, not followed
        "bindline/gate/xlsx.py": "exec('import socket')\n",
        "bindline/view.py": "import os\n",  # reached only through cli.py
        "bindline/gate/registry.py": "eval('1')\n",
    }
    for planted, line in plants.items():
        copy = tmp_path / planted.replace("/", "_").removesuffix(".py")
        shutil.copytree(SRC, copy)
        target = copy / planted
        target.write_text(line + target.read_text(encoding="utf-8"), encoding="utf-8")
        assert violations(copy), planted


def test_a3_04_nothing_in_the_wheel_imports_the_model_adapter_or_the_tools() -> None:
    """ADR-0038 item 2: no module under src/bindline/ imports tools.models (or any of tools/)."""
    for path in sorted((SRC / "bindline").rglob("*.py")):
        names = _imports(ast.parse(path.read_text(encoding="utf-8")))
        assert not [n for n in names if n.split(".")[0] == "tools"], path
