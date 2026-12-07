"""Tests for tools/t2/sandbox.py, IDs S-01..S-11 (docs/t2/generator-design.md, T2G-F8, R6, R8).

They need Linux with `bwrap` and `prlimit` able to start a sandbox, as on the box that adjudicates;
where it cannot start (for example a CI runner that blocks user namespaces) they are skipped, and
`available()` says so. Suites here are hand-written; no T2 item is drawn.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from tools.t2 import adjudicate as adj
from tools.t2 import sandbox

pytestmark = pytest.mark.skipif(not sandbox.available(), reason="the sandbox cannot start here")

SUBJECT = "def tally(xs):\n    return len(xs)\n"
MUTANT = "def tally(xs):\n    return len(xs) + 1\n"


def suite(*lines: str) -> str:
    body = "".join(f"    {line}\n" for line in lines)
    return f"from subject import tally\n\n\ndef test_one():\n{body}"


def test_s01_a_suite_passes_only_with_exit_0_and_ok() -> None:
    tests = suite("assert tally([1, 2]) == 2")
    assert sandbox.run_suite(SUBJECT, tests)
    assert not sandbox.run_suite(MUTANT, tests)
    runs = sandbox.suite_runs(SUBJECT, MUTANT, tests)
    assert runs == adj.SuiteRuns(passes_original=True, passes_mutant=False)
    assert adj.testgen_mutant(runs) == "correct"
    assert adj.testgen_mutant(sandbox.suite_runs(SUBJECT, MUTANT, suite("pass"))) == "wrong"


@pytest.mark.parametrize(
    "line",
    [
        "import socket; socket.create_connection(('1.1.1.1', 53), timeout=2)",
        "open('/usr/t2-escape', 'w')",
        "open('/root/t2-escape', 'w')",
        "assert 'HOME' in __import__('os').environ",
        "import numpy",
    ],
)
def test_s02_no_network_no_writes_outside_no_environment_no_site_packages(line: str) -> None:
    assert not sandbox.run_suite(SUBJECT, suite(line))


def test_s03_the_hash_seed_is_fixed_at_0() -> None:
    expected = subprocess.run(
        [sys.executable, "-c", "print(hash('t2'))"],
        env={**os.environ, "PYTHONHASHSEED": "0"},
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert sandbox.run_suite(SUBJECT, suite(f"assert hash('t2') == {expected}"))
    assert sandbox.run_suite(
        SUBJECT, suite("assert __import__('os').environ['PYTHONHASHSEED'] == '0'")
    )


@pytest.mark.parametrize(
    ("line", "limits"),
    [
        ("for _ in iter(int, 1): pass", sandbox.Limits(cpu_seconds=1)),
        ("__import__('time').sleep(60)", sandbox.Limits(wall_seconds=2)),
        ("open('big', 'wb').write(bytes(2 << 20))", sandbox.LIMITS),
        ("bytearray(2 << 30)", sandbox.LIMITS),
    ],
)
def test_s04_a_limit_or_the_wall_kill_means_does_not_pass(
    line: str, limits: sandbox.Limits
) -> None:
    started = time.monotonic()
    assert not sandbox.run_suite(SUBJECT, suite(line), limits=limits)
    assert time.monotonic() - started < limits.wall_seconds + 5


def test_s05_output_past_the_cap_is_discarded_so_a_flooding_suite_does_not_pass() -> None:
    assert sandbox.run_suite(SUBJECT, suite("print('x' * 1000)"))
    assert not sandbox.run_suite(SUBJECT, suite("print('x' * (200 << 10))"))


def test_s06_the_limits_are_the_designs() -> None:
    assert sandbox.Limits(10, 1 << 30, 1 << 20, 30.0, 64 << 10) == sandbox.LIMITS


def test_s07_a_sandbox_that_cannot_start_is_a_harness_fault(tmp_path: Path) -> None:
    with pytest.raises(sandbox.HarnessFaultError):
        sandbox.run_suite(SUBJECT, suite("pass"), bwrap=str(tmp_path / "missing"))
    fake = tmp_path / "bwrap"
    fake.write_text("#!/bin/sh\necho 'bwrap: setting up uid map: Permission denied' >&2\nexit 1\n")
    fake.chmod(0o755)
    with pytest.raises(sandbox.HarnessFaultError):
        sandbox.run_suite(SUBJECT, suite("pass"), bwrap=str(fake))
    assert not sandbox.available(bwrap=str(fake))
    crash = tmp_path / "crash"
    crash.write_text("#!/bin/sh\necho 'Fatal Python error: init' >&2\nexit 1\n")
    crash.chmod(0o755)
    with pytest.raises(sandbox.HarnessFaultError):
        sandbox.run_suite(SUBJECT, suite("pass"), bwrap=str(crash))
    assert not sandbox.available(bwrap=str(crash))
    forged = suite("import os, sys; sys.stderr.write('bwrap: x'); sys.stderr.flush(); os._exit(1)")
    assert sandbox.run_suite(SUBJECT, forged) is False


def test_s08_each_run_gets_a_fresh_directory_outside_the_repository() -> None:
    probe = "import os; assert not os.path.exists('left_over') and 'bindline' not in os.getcwd()"
    write = "open('left_over', 'w').write('x')"
    assert sandbox.run_suite(SUBJECT, suite(write, probe.replace("not os.path", "os.path")))
    assert sandbox.run_suite(SUBJECT, suite(probe))


def sleepers() -> list[str]:
    """Host processes whose command line is exactly `sleep 13.13`."""
    found = []
    for proc in Path("/proc").iterdir():
        try:
            if (proc / "cmdline").read_bytes() == b"sleep\x0013.13\x00":
                found.append(proc.name)
        except OSError:
            continue
    return found


def test_s09_no_process_outlives_its_run() -> None:
    spawn = "import subprocess; subprocess.Popen(['sleep', '13.13'], start_new_session=True)"
    started = time.monotonic()
    assert sandbox.run_suite(SUBJECT, suite(spawn))
    assert time.monotonic() - started < 5  # a survivor would hold the pipe for 13 s
    assert sleepers() == []


def test_s10_a_suite_gets_no_stdin() -> None:
    started = time.monotonic()
    assert not sandbox.run_suite(SUBJECT, suite("input()"))
    assert time.monotonic() - started < 10


def test_s11_only_the_pinned_minor_version_adjudicates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "version_info", (3, 13, 0, "final", 0))
    with pytest.raises(sandbox.HarnessFaultError):
        sandbox.run_suite(SUBJECT, suite("pass"))
