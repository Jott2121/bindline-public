"""Tests for tools/release/third_party.py (S16-1): the committed NOTICE and SBOM match the lock."""

import json
import shutil
from importlib import metadata
from pathlib import Path

import pytest
from tools.release import third_party as tp

REPO = Path(tp.__file__).resolve().parents[2]

LOCK = """version = 1

[[package]]
name = "demo"
version = "0.1.0"
source = { editable = "." }
dependencies = [{ name = "Alpha_Pkg" }]

[package.dev-dependencies]
dev = [{ name = "pytest" }]

[[package]]
name = "alpha-pkg"
version = "1.0"
dependencies = [{ name = "beta" }, { name = "beta" }]

[[package]]
name = "beta"
version = "2.5"

[[package]]
name = "pytest"
version = "9.0"
"""


def project(tmp_path: Path, notice: str = "demo\nCopyright X\n") -> Path:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\n', "utf-8")
    (tmp_path / "uv.lock").write_text(LOCK, "utf-8")
    (tmp_path / "NOTICE").write_text(notice, "utf-8")
    return tmp_path


def fake(name: str, version: str) -> tp.Package:
    return tp.Package(name, version, "MIT", ("LICENSE",))


def test_committed_notice_and_sbom_match_the_lock() -> None:
    """TP-01: the committed files equal a fresh render (the real lock, the synced venv)."""
    if shutil.which("uv") is None:
        pytest.skip("uv is not on PATH")
    assert tp.main(["--check"]) == 0


def test_committed_notice_lists_exactly_the_runtime_packages() -> None:
    """TP-02: the runtime set is pydantic's closure, with no dev or oracle package."""
    runtime = tp.runtime_packages(REPO)
    assert set(runtime) == {
        "annotated-types",
        "pydantic",
        "pydantic-core",
        "typing-extensions",
        "typing-inspection",
    }
    notice = (REPO / "NOTICE").read_text("utf-8")
    for name, version in runtime.items():
        assert f"  {name} {version}: " in notice
    assert "ciw" not in notice
    assert "pytest" not in notice


def test_committed_sbom_has_the_same_packages_and_no_clock_fields() -> None:
    """TP-03: the SBOM names the runtime packages, with no serial number or timestamp."""
    doc = json.loads((REPO / tp.SBOM).read_text("utf-8"))
    assert doc["bomFormat"] == "CycloneDX"
    assert doc["specVersion"] == "1.5"
    assert "serialNumber" not in doc
    assert "timestamp" not in doc["metadata"]
    names = {c["name"] for c in doc["components"]}
    assert names == set(tp.runtime_packages(REPO))


def test_runtime_closure_follows_dependencies_but_not_groups(tmp_path: Path) -> None:
    """TP-04: transitive packages are in, dev groups are out, names are normalised."""
    assert tp.runtime_packages(project(tmp_path)) == {"alpha-pkg": "1.0", "beta": "2.5"}


def test_runtime_closure_stops_on_a_missing_lock_entry(tmp_path: Path) -> None:
    """TP-05: a dependency with no lock entry is an error, not a skipped line."""
    root = project(tmp_path)
    (root / "uv.lock").write_text(
        LOCK.replace('[[package]]\nname = "beta"', '[[package]]\nname = "b"'), "utf-8"
    )
    with pytest.raises(tp.NoticeError, match="beta"):
        tp.runtime_packages(root)


def test_notice_keeps_the_head_and_replaces_an_old_section(tmp_path: Path) -> None:
    """TP-06: a second run gives the same bytes, and the text above the heading survives."""
    root = project(tmp_path)
    first = tp.notice_text(root, fake)
    assert first.startswith("demo\nCopyright X\n\nThird-party notices\n")
    assert "  alpha-pkg 1.0: MIT\n  beta 2.5: MIT\n" in first
    (root / "NOTICE").write_text(first, "utf-8")
    assert tp.notice_text(root, fake) == first


def test_installed_rejects_a_version_that_differs_from_the_lock() -> None:
    """TP-07: the installed version must equal the locked one."""
    with pytest.raises(tp.NoticeError, match=r"uv\.lock says 0\.0\.1"):
        tp.installed("pydantic", "0.0.1")


def test_installed_rejects_a_package_that_is_not_installed() -> None:
    """TP-08: a missing package is an error that names the fix."""
    with pytest.raises(tp.NoticeError, match="not installed"):
        tp.installed("no-such-package-xyz", "1")


def test_installed_reads_licence_and_file_from_metadata() -> None:
    """TP-09: pydantic's licence is MIT, with a LICENSE file."""
    version = tp.runtime_packages(REPO)["pydantic"]
    pkg = tp.installed("pydantic", version)
    assert (pkg.licence, pkg.licence_files) == ("MIT", ("LICENSE",))


def test_installed_rejects_a_package_with_no_license_expression(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TP-13: a licence named only in a classifier is not read; the run stops and says why."""
    dist = metadata.distribution("pydantic")

    class Meta:
        def get(self, key: str) -> str | None:
            return None if key == "License-Expression" else "x"

        def get_all(self, _key: str) -> list[str]:
            return ["License :: OSI Approved :: MIT License"]

    class Dist:
        version, metadata, files = dist.version, Meta(), dist.files

    monkeypatch.setattr(metadata, "distribution", lambda _name: Dist())
    with pytest.raises(tp.NoticeError, match="no License-Expression"):
        tp.installed("pydantic", dist.version)


def test_clean_sbom_drops_serial_and_timestamp_only() -> None:
    """TP-10: two exports that differ only in serial and timestamp clean to the same text."""
    a = {"serialNumber": "urn:uuid:1", "metadata": {"timestamp": "t1", "tools": [1]}, "x": 1}
    b = {"serialNumber": "urn:uuid:2", "metadata": {"timestamp": "t2", "tools": [1]}, "x": 1}
    assert tp.clean_sbom(json.dumps(a)) == tp.clean_sbom(json.dumps(b))
    kept = json.loads(tp.clean_sbom(json.dumps(a)))
    assert kept == {"metadata": {"tools": [1]}, "x": 1}
    assert tp.clean_sbom(json.dumps(a)).endswith("}\n")


def test_check_mode_flags_a_stale_file_and_write_mode_fixes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """TP-11: --check exits 1 on a stale file and leaves it alone; a plain run rewrites it."""
    root = project(tmp_path)
    monkeypatch.setattr(tp, "installed", fake)
    monkeypatch.setattr(tp, "sbom_text", lambda _root: "{}\n")
    monkeypatch.setattr(tp, "outputs", lambda r, lookup=fake: {
        "NOTICE": tp.notice_text(r, lookup), tp.SBOM: "{}\n"})  # fmt: skip
    (root / tp.SBOM).write_text("{ }\n", "utf-8")
    before = (root / "NOTICE").read_text("utf-8")
    assert tp.main(["--root", str(root), "--check"]) == 1
    assert (root / "NOTICE").read_text("utf-8") == before
    err = capsys.readouterr().err
    assert "NOTICE is out of date" in err
    assert f"{tp.SBOM} is out of date" in err
    assert tp.main(["--root", str(root)]) == 0
    assert tp.main(["--root", str(root), "--check"]) == 0
    assert (root / tp.SBOM).read_text("utf-8") == "{}\n"


def test_main_exits_2_when_the_lock_cannot_be_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """TP-12: an unusable lock is exit 2 with a message, not a traceback."""
    root = project(tmp_path)
    (root / "uv.lock").write_text(LOCK.replace('name = "demo"', 'name = "other"'), "utf-8")
    assert tp.main(["--root", str(root), "--check"]) == 2
    assert "third_party:" in capsys.readouterr().err
