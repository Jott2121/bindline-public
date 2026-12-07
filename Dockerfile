# Runs the README quickstart from a clean checkout and writes the gate's outputs to /out.
# Built and run on 2026-12-06 (arm64, Colima): exit 20 and the three outputs byte-identical to
# T4's runner receipt at b0e8ba3 (docs/guide/install.md). amd64 has not been built or run.
#
#   docker build -t bindline .
#   mkdir -p out && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/out:/out" bindline
#
# The container exits with the gate's own code: 20 on the quickstart, which blocks claims
# (docs/gate/design.md, G-4).
# It runs as the non-root user `bindline` (uid 10001): on a Linux host the files in out/ are
# owned by uid 10001, and out/ must be writable by it, or pass --user "$(id -u):$(id -g)".

# python:3.12-slim, pinned by its multi-architecture index digest (Docker Hub, read 2026-12-06).
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

# uv at the version CI pins (.github/workflows/ci.yml, setup-uv `version`), installed from
# PyPI's wheels with pip's hash checking: the two hashes are PyPI's SHA-256 of the
# manylinux x86_64 and aarch64 wheels of uv 0.13.1 (read 2026-12-06), so either architecture
# is meant to build (only arm64 has been) and any other file is refused.
RUN printf '%s\n' \
      'uv==0.13.1 \' \
      '  --hash=sha256:696dcf6d807d85da978f4db8472da81dccc1254b18b52cbd1367c4d923c421e0 \' \
      '  --hash=sha256:ccbe233d4bce39865af7c30ec1fb28b0cc353f9d51711629f54fca71b8db7382' \
      > /tmp/uv-req.txt \
 && pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/uv-req.txt \
 && rm /tmp/uv-req.txt \
 && uv --version

ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:${PATH}"
WORKDIR /app

# Only what the demo needs (.dockerignore keeps everything else out of the context).
COPY pyproject.toml uv.lock README.md LICENSE NOTICE ./
COPY src ./src
COPY examples/quickstart ./examples/quickstart
RUN uv sync --locked --no-dev --no-default-groups --no-editable

# A non-root user for the run, after the sync, so the installed files stay root's and read-only
# to it; only /out is its own.
RUN useradd --create-home --uid 10001 bindline \
 && chmod -R a+rX /app/examples \
 && mkdir /out \
 && chown bindline /out
USER bindline
CMD ["bindline", "check", "examples/quickstart/plan.csv", \
     "--cards", "examples/quickstart/cards", \
     "--rules", "examples/quickstart/rules", \
     "--as-of", "2026-12-01T00:00:00Z", "--out", "/out"]
