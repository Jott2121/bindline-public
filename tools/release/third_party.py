"""Third-party notices and the software bill of materials (S16-1, ADR-0038).

Writes two committed files from `uv.lock`, and checks them:

- The "Third-party notices" section at the end of `NOTICE`: every package `bindline` needs at
  runtime, with its version and licence. The runtime set is the closure of the project's own
  `dependencies` in `uv.lock`; dependency groups (dev, oracle) are not in it.
- `sbom.cdx.json`: the CycloneDX 1.5 export of the same set, from `uv export`, with the two
  fields that change on every run (`serialNumber` and `metadata.timestamp`) removed.

Versions come from `uv.lock`. Licences come from the installed package's metadata
(`License-Expression`, the SPDX field; the older `License` field and the classifiers are not
read), so run it with `uv run`. A version that differs from the lock, or a package with no
`License-Expression` or no licence file, stops the run. Exit 0 ok, 1 a file is out of date
(`--check`), 2 cannot run.
Standard library only, plus importlib.metadata.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HEADING = "Third-party notices"
SBOM = "sbom.cdx.json"
UV_EXPORT = (
    "export",
    "--format",
    "cyclonedx1.5",
    "--locked",
    "--no-dev",
    "--no-default-groups",
    "--preview-features",
    "sbom-export",
)


class NoticeError(Exception):
    """The lock, the installed packages or the files cannot support the output."""


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    licence: str
    licence_files: tuple[str, ...]


Lookup = Callable[[str, str], Package]


def normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def runtime_packages(root: Path) -> dict[str, str]:
    """Name to locked version, for the closure of the project's own runtime dependencies."""
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    lock = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))
    by_name = {normalise(p["name"]): p for p in lock["package"]}
    top = normalise(project["name"])
    if top not in by_name:
        raise NoticeError(f"uv.lock has no entry for the project {top!r}")
    found: dict[str, str] = {}
    todo = [normalise(d["name"]) for d in by_name[top].get("dependencies", [])]
    while todo:
        name = todo.pop()
        if name in found:
            continue
        if name not in by_name:
            raise NoticeError(f"uv.lock has no entry for {name!r}")
        found[name] = by_name[name]["version"]
        todo.extend(normalise(d["name"]) for d in by_name[name].get("dependencies", []))
    return dict(sorted(found.items()))


def installed(name: str, version: str) -> Package:
    """The licence of the installed package, checked against the locked version."""
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError as err:
        raise NoticeError(f"{name} is not installed; run `uv sync --locked`") from err
    if dist.version != version:
        raise NoticeError(f"{name}: installed {dist.version}, uv.lock says {version}")
    meta = dist.metadata
    licence = meta.get("License-Expression")
    if not licence:
        raise NoticeError(
            f"{name} {version}: the metadata has no License-Expression (the License field and "
            "the classifiers are not read), so its licence cannot be listed"
        )
    found = (str(f) for f in dist.files or [])
    files = tuple(sorted(f.split("/licenses/", 1)[1] for f in found if "/licenses/" in f))
    if not files:
        raise NoticeError(f"{name} {version}: no licence file in the installed package")
    return Package(name, version, licence, files)


def render_section(packages: Sequence[Package]) -> str:
    lines = [
        HEADING,
        "",
        "Bindline needs these packages at runtime. This section is generated from uv.lock by",
        "tools/release/third_party.py. Do not edit it by hand. Dev and test tools are not listed.",
        "",
    ]
    lines += [f"  {p.name} {p.version}: {p.licence}" for p in packages]
    lines += [
        "",
        "The full licence text of each package is the file listed below, inside the package's",
        "wheel at <name>-<version>.dist-info/licenses/ (the PyPI distribution of that version).",
        "",
    ]
    lines += [f"  {p.name}: {', '.join(p.licence_files)}" for p in packages]
    return "\n".join(lines) + "\n"


def notice_text(root: Path, lookup: Lookup = installed) -> str:
    """The whole NOTICE: the existing text before the heading, then the generated section."""
    current = (root / "NOTICE").read_text(encoding="utf-8")
    head = current.split("\n" + HEADING + "\n", 1)[0]
    packages = [lookup(n, v) for n, v in runtime_packages(root).items()]
    return head.rstrip("\n") + "\n\n" + render_section(packages)


def clean_sbom(raw: str) -> str:
    """The export without its serial number and timestamp, in a fixed layout."""
    doc = json.loads(raw)
    doc.pop("serialNumber", None)
    doc.get("metadata", {}).pop("timestamp", None)
    return json.dumps(doc, indent=2) + "\n"


def sbom_text(root: Path) -> str:
    uv = shutil.which("uv")
    if uv is None:
        raise NoticeError("uv is not on PATH")
    done = subprocess.run(  # noqa: S603
        [uv, *UV_EXPORT], cwd=root, capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise NoticeError(f"uv export failed: {done.stderr.strip()[:300]}")
    return clean_sbom(done.stdout)


def outputs(root: Path, lookup: Lookup = installed) -> dict[str, str]:
    return {"NOTICE": notice_text(root, lookup), SBOM: sbom_text(root)}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", maxsplit=1)[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if a file differs")
    parser.add_argument("--root", type=Path, default=REPO)
    args = parser.parse_args(argv)
    try:
        want = outputs(args.root)
    except NoticeError as err:
        sys.stderr.write(f"third_party: {err}\n")
        return 2
    stale = [
        name
        for name, text in want.items()
        if not (args.root / name).is_file()
        or (args.root / name).read_text(encoding="utf-8") != text
    ]
    if args.check:
        for name in stale:
            sys.stderr.write(f"third_party: {name} is out of date; run it without --check\n")
        return 1 if stale else 0
    for name in stale:
        (args.root / name).write_text(want[name], encoding="utf-8")
        sys.stdout.write(f"wrote {name}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
