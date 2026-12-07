# Install

Bindline needs Python 3.12 (`requires-python` is `>=3.12,<3.13`) and one runtime dependency, pydantic. The steps below use [uv](https://docs.astral.sh/uv/).

## From a clone

```sh
git clone https://github.com/<owner>/<repository>.git
cd <repository>
uv sync --locked
uv run bindline --version
```

`--locked` installs exactly what `uv.lock` pins. If the lock file and `pyproject.toml` disagree, the command stops. Do not drop the flag to get past that.

To check the install, run the quickstart from `README.md`. It exits with code 20, which means at least one block. That is the expected result (`WRITEUP.md`, "Reproduce").

## From the wheel, offline

`tools/release/wheel_check.py` builds the wheel and installs it with no network. It then runs the installed `bindline check` on the quickstart and compares every output file's SHA-256 with the T4 runner receipt. Run it from a clone, after `uv sync --locked`, so uv's cache already holds the locked packages:

```sh
uv run --locked python -m tools.release.wheel_check --work /path/to/new-or-empty-folder
```

What it does, in order:

1. `uv build --offline` writes one wheel and one source archive into `DIR/dist`.
2. `uv export` writes the runtime pins from `uv.lock` (no dev packages).
3. `uv venv --offline` makes a fresh environment in `DIR/venv`.
4. `uv pip install --offline` installs those pins and the wheel. `--offline` resolves from uv's local cache only. If a package is missing from the cache, the run stops with exit 1. It does not fetch it.
5. It checks that `bindline` imports from the new environment, runs `bindline check` on the quickstart, and compares the output hashes.

With `--deps-online`, the runtime pins come from the package index instead of the cache, and `bindline` itself still installs only from the built wheel (`--offline --no-deps`). This mode exists for CI runners whose uv cache directory is not passed in (setup-uv sets UV_CACHE_DIR, which the minimal environment drops; pass `--cache-dir`). Offline is the default and the claim.

Exit codes: 0 ok, 1 a check failed, 2 cannot run (for example, `uv` is not on the path). The work folder must not exist or must be empty.

To install the wheel yourself, take it from `DIR/dist` and give `uv pip install` the wheel and the pins file `DIR/runtime-requirements.txt`.

Regenerate `NOTICE` and `sbom.cdx.json` (`uv run --locked python -m tools.release.third_party`) with the uv version CI pins, 0.13.1, because the SBOM records the uv version that wrote it.

## Docker

The `Dockerfile` runs the quickstart from a clean clone and writes the gate's three output files to `/out`:

```sh
docker build -t bindline .
mkdir -p out
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/out:/out" bindline
```

The container exits with the gate's own code. On the quickstart that is 20, which means blocked claims.

Details from the file:

- The base image is `python:3.12-slim`, pinned by digest.
- uv 0.13.1 is installed from PyPI with pip's hash checking, against the SHA-256 of its x86-64 and arm64 Linux wheels.
- The image installs the locked runtime packages only (`uv sync --locked --no-dev --no-default-groups --no-editable`).
- The container runs as a non-root user, `bindline` (uid 10001), which owns `/out`. On a Linux host the bind-mounted `out/` must be writable by that uid, and the files are owned by it; or create `out/` first and pass `--user "$(id -u):$(id -g)"` to `docker run`.
- The image holds all of `examples/quickstart` (its plan, actuals, cards and rules), and nothing else of the demo.

### Verified build

On 2026-12-06 the image was built from a clean clone of `release/s16-docker-verify` (commit `8b8b875`) on macOS with Colima 0.10.3 (Docker 29.5.2, arm64), and run as shown above:

- the build pinned `python:3.12-slim` by digest and installed uv 0.13.1 through pip's hash check;
- the container exited 20 (blocked);
- `blocked_claims.csv`, `blocked_claims.html` and `receipt.json` were byte-identical to the T4 runner receipt at `b0e8ba3` (`data-manifests/t4/20261203T235237Z-runner.json`, `runs[0].files`).

With Colima, run from a folder under your home folder, which it shares with its VM. Run from a folder it does not share (one under `/private/tmp` was tried), `out/` stays empty and the gate exits 2 with a permission error on `/out`.

No amd64 image has been built or run. An attempt with `docker build --platform linux/amd64` on this machine ran its first steps as arm64 (Docker's legacy builder ignored the flag for `FROM` and `RUN`) and stopped at the first `COPY`. So the x86-64 uv wheel hash in the `Dockerfile` has not been exercised by a build.

## Platforms

- macOS: the local loop and the wheel check run here, and the wheel installs fully offline.
- Linux from a clone: CI runs the whole test suite on `ubuntu-24.04`, and T4's result of record ran there (RESULTS.md line 19).
- Linux wheel: the wheel check passes in CI on `ubuntu-24.04`, where it may use the `--deps-online` fallback. So the fully offline install is confirmed on macOS only.
- Linux Docker, arm64: verified in Colima's Linux VM on macOS (see Verified build above). On a native Linux host the non-root user's file ownership (uid 10001) has not been run.
- Linux Docker, amd64: not verified; no amd64 image has been built.
- Windows: not checked. A Windows check needs a workflow change, which needs the project owner's approval, so stage 16 exits with Windows unchecked (ADR-0038, item 4). Treat Windows as unsupported.

## Next

[Run](run.md) covers your own plan.
