"""T2's suite sandbox (docs/t2/generator-design.md, T2G-F8, readings R6 and R8). Linux only.

Each suite run gets a fresh temporary directory under the system temporary directory, outside the
repository and `$BINDLINE_DATA`, holding `subject.py`, `answer_tests.py` (the model's block, byte
for byte) and a copy of the committed `runner.py`. It runs as

    prlimit <limits> -- bwrap --unshare-all --die-with-parent --new-session --clearenv
        --setenv PYTHONHASHSEED 0 <mounts> <python> -P -s -S runner.py

so with no network, no inherited environment, no stdin and a fixed hash seed. The mounts are
/usr and the pinned interpreter's own install directory, read-only, never ~; the temporary
directory, the only path whose writes reach the host; and a minimal /dev and /proc. Only Python
3.12, the pinned minor version, adjudicates. Limits: RLIMIT_CPU 10 s, RLIMIT_AS 1 GiB, RLIMIT_FSIZE
1 MiB, and a 30 s wall-clock kill of bwrap, which takes the pid namespace and every process in it
with it. There is no RLIMIT_NPROC: it is not enforced for root and counts all of a user's processes
otherwise (Fable B-1 on #58); the pid namespace bounds the suite's processes to its run. Stdout and
stderr are each kept up to 64 KiB and the rest read and discarded. This guards against accidents,
not a hostile model.

A suite passes only with exit 0, a first stdout line from the runner (`runner.STARTED`) and a last
line `ok <n>`, within the limits; anything else does not pass (R6). Without the runner's first
line the sandbox did not start: a HarnessFaultError, not a result, whatever stderr says; it is
fixed and the adjudication run (R8). No output or item content is printed or raised.
"""

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from tools.t2 import runner
from tools.t2.adjudicate import SuiteRuns

OK = re.compile(r"ok [1-9][0-9]*")


@dataclass(frozen=True)
class Limits:
    cpu_seconds: int = 10
    memory_bytes: int = 1 << 30
    file_bytes: int = 1 << 20
    wall_seconds: float = 30.0
    output_bytes: int = 64 << 10


LIMITS = Limits()


class HarnessFaultError(RuntimeError):
    """The sandbox could not start; no suite result exists (R8)."""


def _command(directory: Path, limits: Limits, bwrap: str) -> list[str]:
    if tuple(sys.version_info[:2]) != (3, 12):
        raise HarnessFaultError("the adjudicating interpreter is not Python 3.12")
    python = Path(sys.executable).resolve()
    install = python.parents[1]
    mounts = ["--ro-bind", "/usr", "/usr"]
    mounts += ["--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64"]
    mounts += ["--symlink", "usr/bin", "/bin", "--dev", "/dev", "--proc", "/proc"]
    if not install.is_relative_to("/usr"):
        mounts += ["--ro-bind", str(install), str(install)]
    mounts += ["--bind", str(directory), str(directory), "--chdir", str(directory)]
    return [
        "prlimit",
        f"--cpu={limits.cpu_seconds}",
        f"--as={limits.memory_bytes}",
        f"--fsize={limits.file_bytes}",
        "--",
        bwrap,
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--setenv",
        "PYTHONHASHSEED",
        "0",
        *mounts,
        str(python),
        "-P",
        "-s",
        "-S",
        "runner.py",
    ]


def _drain(stream: IO[bytes], cap: int, kept: bytearray) -> None:
    while chunk := stream.read(1 << 16):
        kept += chunk[: max(0, cap - len(kept))]


def _wait(
    proc: "subprocess.Popen[bytes]", limits: Limits, out: bytearray, err: bytearray
) -> int | None:
    """The exit code, or None after the wall-clock kill; both pipes are drained meanwhile."""
    pipes = ((proc.stdout, out), (proc.stderr, err))
    readers = [
        threading.Thread(target=_drain, args=(pipe, limits.output_bytes, kept))
        for pipe, kept in pipes
    ]
    for reader in readers:
        reader.start()
    try:
        code: int | None = proc.wait(timeout=limits.wall_seconds)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        code = None
    for reader in readers:
        reader.join()
    return code


def run_suite(subject: str, tests: str, *, limits: Limits = LIMITS, bwrap: str = "bwrap") -> bool:
    """True if `tests` pass on `subject` in the sandbox (T2G-F8), else False."""
    directory = Path(tempfile.mkdtemp(prefix="t2-suite-"))
    try:
        (directory / "subject.py").write_text(subject, encoding="utf-8")
        (directory / "answer_tests.py").write_text(tests, encoding="utf-8")
        shutil.copyfile(runner.__file__, directory / "runner.py")
        out, err = bytearray(), bytearray()
        command = _command(directory, limits, bwrap)
        try:
            proc = subprocess.Popen(  # noqa: S603 - fixed binaries, arguments built here
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                env={"PATH": os.environ.get("PATH", "")},
            )
        except OSError as exc:
            raise HarnessFaultError(type(exc).__name__) from None
        with proc:
            code = _wait(proc, limits, out, err)
        lines = out.decode("utf-8", "replace").splitlines()
        if not lines or lines[0] != runner.STARTED:
            raise HarnessFaultError("the runner did not start")
        return code == 0 and OK.fullmatch(lines[-1]) is not None
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def suite_runs(original: str, mutant: str, tests: str) -> SuiteRuns:
    """The suite on the original, then on the mutant, each in its own run, serially (T2G-F8)."""
    return SuiteRuns(run_suite(original, tests), run_suite(mutant, tests))


def available(*, bwrap: str = "bwrap") -> bool:
    """Whether the sandbox starts here. A sandbox that starts but fails a trivial suite is
    available, so the tests that use it fail rather than skip."""
    try:
        run_suite("", "def test_ok():\n    pass\n", bwrap=bwrap)
    except HarnessFaultError:
        return False
    return True
