"""Pre-registered tests for tools/data/aidev_pin.py and the data-manifest schema (plan §4.2, W1-15).

IDs D-01..D-08. Every Hugging Face call is replaced by a fake: no test touches the network.
"""

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import huggingface_hub
import jsonschema
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from tools.data import aidev_pin as ap

REPO = Path(ap.__file__).resolve().parents[2]
SCHEMA = json.loads((REPO / "schemas" / "data-manifest.v0.schema.json").read_text(encoding="utf-8"))
REV = "0123456789abcdef0123456789abcdef01234567"
TABLES = [
    "--table",
    "pull_request/*.parquet=pull_request",
    "--table",
    "repository.parquet=repository",
]

Run = Callable[..., tuple[int, str, str]]


def parquet(path: Path, rows: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({"id": list(range(rows))}), path)


def make_data(tmp_path: Path) -> Path:
    """A $BINDLINE_DATA root holding aidev/<REV>/ with two sharded tables and a README."""
    root = tmp_path / "data"
    pinned = root / "aidev" / REV
    parquet(pinned / "pull_request" / "part-0.parquet", 3)
    parquet(pinned / "pull_request" / "part-1.parquet", 2)
    parquet(pinned / "repository.parquet", 4)
    (pinned / "README.md").write_text("synthetic\n", encoding="utf-8")
    return root


@pytest.fixture
def run(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Run:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("BINDLINE_DATA", raising=False)

    def _run(*args: str) -> tuple[int, str, str]:
        code = ap.main(list(args))
        out, err = capsys.readouterr()
        return code, out, err

    return _run


def write_manifest(run: Run, data: Path, out: Path) -> dict[str, Any]:
    code, _, err = run(
        "manifest",
        REV,
        "--data-root",
        str(data),
        "--out",
        str(out),
        "--evidence",
        "fixture",
        *TABLES,
    )
    assert (code, err) == (0, "")
    manifest: dict[str, Any] = json.loads(out.read_text(encoding="utf-8"))
    return manifest


def test_d01_manifest_is_schema_valid_and_counts_rows(run: Run, tmp_path: Path) -> None:
    data = make_data(tmp_path)
    m = write_manifest(run, data, tmp_path / "aidev.json")
    jsonschema.validate(m, SCHEMA)
    assert (m["dataset"], m["repo_type"], m["revision"]) == ("hao-li/AIDev", "dataset", REV)
    assert m["row_counts"] == {"pull_request": 5, "repository": 4}
    paths = [f["path"] for f in m["files"]]
    assert (
        paths
        == sorted(paths)
        == [
            "README.md",
            "pull_request/part-0.parquet",
            "pull_request/part-1.parquet",
            "repository.parquet",
        ]
    )
    readme = m["files"][0]
    body = (data / "aidev" / REV / "README.md").read_bytes()
    assert readme == {
        "path": "README.md",
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
    }
    when = datetime.strptime(m["retrieved_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    assert abs((datetime.now(UTC) - when).total_seconds()) < 300


def test_d02_verify_passes_and_prints_row_counts(run: Run, tmp_path: Path) -> None:
    data = make_data(tmp_path)
    write_manifest(run, data, tmp_path / "aidev.json")
    code, out, err = run(
        "verify", "--manifest", str(tmp_path / "aidev.json"), "--data-root", str(data)
    )
    assert (code, err) == (0, "")
    assert "pull_request 5" in out
    assert "repository 4" in out


@pytest.mark.parametrize("change", ["edited", "deleted", "count"])
def test_d03_verify_fails_on_a_changed_pin(run: Run, tmp_path: Path, change: str) -> None:
    data = make_data(tmp_path)
    out = tmp_path / "aidev.json"
    m = write_manifest(run, data, out)
    pinned = data / "aidev" / REV
    if change == "edited":
        with (pinned / "README.md").open("a", encoding="utf-8") as fh:
            fh.write("x")
    elif change == "deleted":
        (pinned / "repository.parquet").unlink()
    else:
        m["row_counts"]["pull_request"] = 932_791
        out.write_text(json.dumps(m), encoding="utf-8")
    code, _, err = run("verify", "--manifest", str(out), "--data-root", str(data))
    assert code == 1
    assert err


def test_d04_verify_fails_if_the_dataset_is_in_the_default_hf_cache(
    run: Run, tmp_path: Path
) -> None:
    data = make_data(tmp_path)
    write_manifest(run, data, tmp_path / "aidev.json")
    stray = tmp_path / "home" / ".cache" / "huggingface" / "hub" / "datasets--hao-li--AIDev"
    stray.mkdir(parents=True)
    (stray / "blob").write_text("x", encoding="utf-8")
    code, _, err = run(
        "verify", "--manifest", str(tmp_path / "aidev.json"), "--data-root", str(data)
    )
    assert code == 1
    assert ".cache/huggingface" in err


BAD_MANIFESTS: dict[str, Callable[[dict[str, Any]], None]] = {
    "revision-main": lambda m: m.update(revision="main"),
    "revision-short": lambda m: m.update(revision=REV[:39]),
    "sha256-short": lambda m: m["files"][0].update(sha256="ab"),
    "negative-bytes": lambda m: m["files"][0].update(bytes=-1),
    "extra-key": lambda m: m.update(extra=1),
    "no-licence-note": lambda m: m.pop("licence_note"),
    "no-files": lambda m: m.update(files=[]),
    "naive-time": lambda m: m.update(retrieved_utc="2026-10-18T23:00:00"),
    "dotdot-path": lambda m: m["files"][0].update(path="../escape"),
    "table-without-rows": lambda m: m["files"][0].update(table="readme"),
}


@pytest.mark.parametrize("mutate", BAD_MANIFESTS.values(), ids=list(BAD_MANIFESTS))
def test_d05_schema_rejects_bad_manifests_and_verify_fails_closed(
    run: Run, tmp_path: Path, mutate: Callable[[dict[str, Any]], None]
) -> None:
    data = make_data(tmp_path)
    out = tmp_path / "aidev.json"
    m = write_manifest(run, data, out)
    mutate(m)
    assert not jsonschema.Draft202012Validator(SCHEMA).is_valid(m)
    out.write_text(json.dumps(m), encoding="utf-8")
    assert run("verify", "--manifest", str(out), "--data-root", str(data))[0] == 2


def refuse_download(**_: object) -> str:
    raise AssertionError("snapshot_download must not be called")


@pytest.mark.parametrize("hf_home", [None, "elsewhere"])
def test_d06_fetch_refuses_unless_hf_home_is_inside_the_data_root(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, hf_home: str | None
) -> None:
    monkeypatch.setattr(huggingface_hub, "snapshot_download", refuse_download)
    if hf_home is None:
        monkeypatch.delenv("HF_HOME", raising=False)
    else:
        monkeypatch.setenv("HF_HOME", str(tmp_path / hf_home))
    assert (
        run("fetch", REV, "--data-root", str(tmp_path / "data"), "--include", "*.parquet")[0] == 2
    )


def test_d06b_fetch_downloads_only_the_pinned_revision_and_patterns(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, object]] = []

    def fake_download(**kwargs: object) -> str:
        calls.append(kwargs)
        return str(kwargs["local_dir"])

    data = tmp_path / "data"
    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_download)
    monkeypatch.setenv("HF_HOME", str(data / "hf-cache"))
    assert run("fetch", "main", "--data-root", str(data), "--include", "*.parquet")[0] == 2
    assert calls == []
    code, _, _ = run(
        "fetch", REV, "--data-root", str(data), "--include", "a/*.parquet", "--include", "b.parquet"
    )
    assert code == 0
    assert calls == [
        {
            "repo_id": "hao-li/AIDev",
            "repo_type": "dataset",
            "revision": REV,
            "allow_patterns": ["a/*.parquet", "b.parquet"],
            "local_dir": str(data / "aidev" / REV),
        }
    ]


def test_d07_commits_lists_id_date_and_title(run: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    commits = [
        SimpleNamespace(
            commit_id="b" * 40, created_at=datetime(2026, 1, 2, tzinfo=UTC), title="v4"
        ),
        SimpleNamespace(commit_id=REV, created_at=datetime(2025, 8, 3, tzinfo=UTC), title="paper"),
    ]
    monkeypatch.setattr(huggingface_hub.HfApi, "list_repo_commits", lambda *_a, **_k: commits)
    code, out, _ = run("commits")
    assert code == 0
    assert out.splitlines() == [
        f"{'b' * 40} 2026-01-02T00:00:00+00:00 v4",
        f"{REV} 2025-08-03T00:00:00+00:00 paper",
    ]


# Committed manifests of another format, each checked by its own test.
OTHER_FORMATS = {"github-pull.json"}  # T1 line 35 as A-0003 words it (ADR-0017)


def test_d08_committed_manifests_match_the_schema() -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    for path in sorted((REPO / "data-manifests").glob("*.json")):
        if path.name not in OTHER_FORMATS:
            jsonschema.validate(json.loads(path.read_text(encoding="utf-8")), SCHEMA)


def test_d08b_the_committed_pull_manifest_has_its_keyed_format() -> None:
    """The whole-pull header and one sorted list of unique keyed page hashes (A-0003)."""
    pull = json.loads((REPO / "data-manifests" / "github-pull.json").read_text(encoding="utf-8"))
    header = {"pull_id", "ledger_created_utc", "first_fetched_utc", "last_fetched_utc"}
    assert set(pull) == header | {"query_sha256", "repositories", "pages", "page_hmac_sha256"}
    pages = pull["page_hmac_sha256"]
    assert pages == sorted(set(pages))
    assert len(pages) == pull["pages"]
    assert all(len(p) == 64 and set(p) <= set("0123456789abcdef") for p in pages)
