"""Pre-registered tests for tools/data/gh_pull.py (plan §4.3, §4.5; T1 Data; W1-26).

IDs P-01..P-18 (PR-11) and P-19..P-22 (PR-11c: the run lock, verify, reset and the measured-rate
ETA, added after two runs collided on one ledger). GitHub is a synthetic in-process fake built from
the GraphQL shapes in plan §4.5; no response was recorded from GitHub, and no test touches the
network.
"""

import gzip
import hashlib
import hmac
import json
import re
import sqlite3
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from tools.data import gh_pull as gp

START = datetime(2026, 10, 19, 18, 0, tzinfo=UTC)
RESET = "2026-10-19T19:00:00Z"
KEY = b"k" * 32
ADOPTION = "2025-03"  # window: PRs created 2024-08-01 to 2025-05-31; pre-window 2024-09 to 2025-02
PRE = ["2024-09", "2024-10", "2024-11", "2024-12", "2025-01", "2025-02"]
POST = ["2025-03", "2025-04", "2025-05"]
LOGINS = ["alice", "bob", "carol", "dave", "erin", "agent-x", "renovate[bot]", "dependabot[bot]"]


@dataclass
class FakePR:
    number: int
    created: str
    author: str | None = "alice"
    author_type: str = "User"
    merged: str | None = None
    merger: str | None = "bob"
    reviews: list[tuple[str | None, str, str, str]] = field(default_factory=list)
    # each review: (login, __typename, state, submittedAt)


@dataclass
class FakeRepo:
    prs: list[FakePR] = field(default_factory=list)
    is_fork: bool = False
    is_archived: bool = False
    spdx: str | None = "MIT"
    missing: bool = False


def _actor(login: str | None, typename: str = "User") -> dict[str, str] | None:
    return None if login is None else {"login": login, "__typename": typename}


class FakeGitHub:
    """Serves the licence, PR-page and review follow-up queries from in-memory repositories."""

    def __init__(
        self,
        repos: dict[str, FakeRepo],
        *,
        page_size: int = 50,
        review_page: int = 50,
        cost: int = 1,
        remaining: int = 4000,
    ) -> None:
        self.repos = repos
        self.page_size = page_size
        self.review_page = review_page
        self.cost = cost
        self.remaining = remaining
        self.scripted: list[gp.Response] = []
        self.calls: list[dict[str, Any]] = []

    def kinds(self) -> list[str]:
        return [_kind(c["query"]) for c in self.calls]

    def __call__(self, body: bytes) -> gp.Response:
        request = json.loads(body)
        self.calls.append(request)
        if self.scripted:
            return self.scripted.pop(0)
        query, var = request["query"], request["variables"]
        rate = {"limit": 5000, "cost": self.cost, "remaining": self.remaining, "resetAt": RESET}
        repo = self.repos.get(f"{var['owner']}/{var['name']}")
        if repo is None or repo.missing:
            errors = [{"type": "NOT_FOUND", "message": "Could not resolve to a Repository"}]
            return _ok({"rateLimit": rate, "repository": None}, errors)
        kind = _kind(query)
        if kind == "prs":
            return _ok({"rateLimit": rate, "repository": self._pr_page(repo, var.get("after"))})
        if kind == "reviews":
            pr = next(p for p in repo.prs if p.number == var["number"])
            reviews = self._reviews(pr, var.get("after"), self.review_page)
            return _ok(
                {
                    "rateLimit": rate,
                    "repository": {"pullRequest": {"number": pr.number, "reviews": reviews}},
                }
            )
        licence = None if repo.spdx is None else {"spdxId": repo.spdx}
        return _ok(
            {
                "rateLimit": rate,
                "repository": {
                    "isFork": repo.is_fork,
                    "isArchived": repo.is_archived,
                    "licenseInfo": licence,
                },
            }
        )

    def _pr_page(self, repo: FakeRepo, after: str | None) -> dict[str, Any]:
        prs = sorted(repo.prs, key=lambda p: p.created, reverse=True)
        start = int(after or 0)
        chunk = prs[start : start + self.page_size]
        nodes = [
            {
                "number": p.number,
                "createdAt": p.created,
                "mergedAt": p.merged,
                "closedAt": p.merged,
                "author": _actor(p.author, p.author_type),
                "mergedBy": _actor(p.merger) if p.merged else None,
                "reviews": self._reviews(p, None, self.review_page),
            }
            for p in chunk
        ]
        more = start + self.page_size < len(prs)
        return {
            "isFork": repo.is_fork,
            "isArchived": repo.is_archived,
            "licenseInfo": {"spdxId": repo.spdx},
            "pullRequests": {
                "pageInfo": {"hasNextPage": more, "endCursor": str(start + self.page_size)},
                "nodes": nodes,
            },
        }

    @staticmethod
    def _reviews(pr: FakePR, after: str | None, size: int) -> dict[str, Any]:
        start = int(after or 0)
        chunk = pr.reviews[start : start + size]
        return {
            "totalCount": len(pr.reviews),
            "pageInfo": {
                "hasNextPage": start + size < len(pr.reviews),
                "endCursor": str(start + size),
            },
            "nodes": [
                {"author": _actor(login, typename), "state": state, "submittedAt": when}
                for login, typename, state, when in chunk
            ],
        }


def _kind(query: str) -> str:
    if "pullRequests(" in query:
        return "prs"
    if "pullRequest(" in query:
        return "reviews"
    return "licence"


def _ok(data: dict[str, Any], errors: list[dict[str, str]] | None = None) -> gp.Response:
    doc: dict[str, Any] = {"data": data}
    if errors:
        doc["errors"] = errors
    return gp.Response(200, {"content-type": "application/json"}, json.dumps(doc).encode())


def _fail(status: int, headers: dict[str, str] | None = None) -> gp.Response:
    return gp.Response(status, headers or {}, b'{"message": "synthetic failure"}')


class FakeClock:
    def __init__(self) -> None:
        self.t = START
        self.sleeps: list[float] = []

    def now(self) -> datetime:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += timedelta(seconds=seconds)

    def clock(self) -> gp.Clock:
        return gp.Clock(now=self.now, sleep=self.sleep, jitter=lambda: 0.0)


def cand(key: str, adoption: str = ADOPTION) -> gp.Candidate:
    owner, name = key.split("/")
    return gp.Candidate(repo_key=key, owner=owner, name=name, adoption=adoption)


def ledger(root: Path) -> sqlite3.Connection:
    return sqlite3.connect(root / "github" / "pull.sqlite")


def job(root: Path, key: str) -> dict[str, Any]:
    with ledger(root) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM jobs WHERE repo_key = ?", (key,)).fetchone()
    return dict(row)


def pages(root: Path, key: str) -> list[tuple[int, int]]:
    with ledger(root) as db:
        rows = db.execute(
            "SELECT page_no, part FROM pages WHERE repo_key = ? ORDER BY page_no, part", (key,)
        ).fetchall()
    return [(int(a), int(b)) for a, b in rows]


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise AssertionError("network access in a test")

    monkeypatch.setattr(urllib.request, "urlopen", refuse)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return tmp_path / "data"


def window_prs() -> list[FakePR]:
    """Five PRs inside the window (2025-01 to 2025-05) and two before it."""
    return [
        FakePR(1, "2025-01-10T00:00:00Z"),
        FakePR(2, "2025-02-10T00:00:00Z"),
        FakePR(3, "2025-03-10T00:00:00Z"),
        FakePR(4, "2025-04-10T00:00:00Z"),
        FakePR(5, "2025-05-10T00:00:00Z"),
        FakePR(6, "2024-07-10T00:00:00Z"),
        FakePR(7, "2024-06-10T00:00:00Z"),
    ]


def test_p01_crash_between_page_write_and_commit_resumes_without_gap_or_duplicate(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo(prs=window_prs())}, page_size=2)
    clock = FakeClock()
    gp.init(root, "pull-1", [cand("o/r1")])
    writes = {"n": 0}

    def crash() -> None:
        writes["n"] += 1
        if writes["n"] == 3:  # licence page, PR page 1, then die after writing PR page 2
            raise RuntimeError("simulated kill -9")

    monkeypatch.setattr(gp, "after_page_write", crash)
    with pytest.raises(RuntimeError, match="kill -9"):
        gp.run(root, hub, clock.clock())
    assert pages(root, "o/r1") == [(0, 0), (1, 0)]
    monkeypatch.setattr(gp, "after_page_write", lambda: None)
    gp.run(root, hub, clock.clock())
    assert pages(root, "o/r1") == [(0, 0), (1, 0), (2, 0), (3, 0)]
    assert job(root, "o/r1")["status"] == "done"
    with ledger(root) as db:
        listed = {Path(p) for (p,) in db.execute("SELECT path FROM pages")}
    on_disk = {p.relative_to(root) for p in (root / "github" / "raw").rglob("*.json.gz")}
    assert on_disk == listed
    gp.derive(root, KEY, set(), set())
    panel = pq.read_table(root / "derived" / "panel_v1.parquet").to_pylist()
    sealed = pq.read_table(root / "sealed" / "post_window.parquet").to_pylist()
    assert sum(r["opened_human"] for r in panel + sealed) == 5


def test_p02_a_403_with_retry_after_is_honoured(root: Path) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo()})
    hub.scripted = [_fail(403, {"Retry-After": "7"})]
    clock = FakeClock()
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, hub, clock.clock())
    assert clock.sleeps[0] == 7
    assert job(root, "o/r1")["status"] == "done"
    assert hub.kinds() == ["licence", "licence", "prs"]


def test_p03_other_failures_back_off_exponentially_from_60_seconds(root: Path) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo()})
    hub.scripted = [
        _fail(502),
        _fail(429),
        _ok({"rateLimit": None, "repository": None}, [{"type": "INTERNAL", "message": "boom"}]),
    ]
    clock = FakeClock()
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, hub, clock.clock())
    assert clock.sleeps[:3] == [60, 120, 240]
    assert job(root, "o/r1")["status"] == "done"


def test_p04_eight_failed_attempts_mark_the_job_failed_and_it_stays_resumable(root: Path) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo(prs=window_prs()), "o/r2": FakeRepo()})
    hub.scripted = [_fail(502)] * 8
    clock = FakeClock()
    gp.init(root, "pull-1", [cand("o/r1"), cand("o/r2")])
    gp.run(root, hub, clock.clock())
    assert clock.sleeps == [60, 120, 240, 480, 960, 1800, 1800]
    failed = job(root, "o/r1")
    assert (failed["status"], failed["attempts"]) == ("failed", 8)
    assert "502" in failed["last_error"]
    assert job(root, "o/r2")["status"] == "done"
    gp.run(root, hub, clock.clock())
    assert job(root, "o/r1")["status"] == "failed"
    gp.run(root, hub, clock.clock(), retry_failed=True)
    assert job(root, "o/r1")["status"] == "done"
    assert job(root, "o/r1")["attempts"] == 0


def test_p05_low_remaining_points_sleep_until_reset(root: Path) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo()}, cost=1, remaining=2)
    clock = FakeClock()
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, hub, clock.clock())
    assert clock.sleeps[0] == pytest.approx(3601)


def test_p06_an_unresolvable_repository_is_gone_with_its_reason(root: Path) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo(missing=True)})
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, hub, FakeClock().clock())
    gone = job(root, "o/r1")
    assert gone["status"] == "gone"
    assert "NOT_FOUND" in gone["last_error"]
    assert hub.kinds() == ["licence"]


def test_p07_only_repositories_passing_the_licence_phase_get_pr_pages(root: Path) -> None:
    repos = {
        "o/fork": FakeRepo(is_fork=True),
        "o/archived": FakeRepo(is_archived=True),
        "o/none": FakeRepo(spdx=None),
        "o/noassert": FakeRepo(spdx="NOASSERTION"),
        "o/other": FakeRepo(spdx="OTHER"),
        "o/bsd4": FakeRepo(spdx="BSD-4-Clause"),
        "o/gpl": FakeRepo(spdx="GPL-3.0-or-later"),
        "o/apache": FakeRepo(spdx="Apache-2.0"),
    }
    hub = FakeGitHub(repos)
    gp.init(root, "pull-1", [cand(k) for k in repos])
    gp.run(root, hub, FakeClock().clock())
    pr_calls = sorted(
        f"{c['variables']['owner']}/{c['variables']['name']}"
        for c in hub.calls
        if _kind(c["query"]) == "prs"
    )
    assert pr_calls == ["o/apache", "o/gpl"]
    with ledger(root) as db:
        rows = dict(db.execute("SELECT repo_key, spdx FROM licences").fetchall())
        allowed = dict(db.execute("SELECT repo_key, allowed FROM licences").fetchall())
    assert rows["o/gpl"] == "GPL-3.0-or-later"
    assert rows["o/none"] is None
    assert [k for k, v in sorted(allowed.items()) if v] == [
        "o/apache",
        "o/archived",
        "o/fork",
        "o/gpl",
    ]
    for key in ("o/fork", "o/archived", "o/none", "o/other"):
        excluded = job(root, key)
        assert (excluded["phase"], excluded["status"]) == ("licence", "done")


def test_p08_pagination_stops_once_created_at_falls_below_the_window(root: Path) -> None:
    prs = [*window_prs(), FakePR(8, "2024-05-10T00:00:00Z"), FakePR(9, "2024-04-10T00:00:00Z")]
    hub = FakeGitHub({"o/r1": FakeRepo(prs=prs)}, page_size=2)
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, hub, FakeClock().clock())
    assert hub.kinds().count("prs") == 3  # pages end with PR 6 (2024-07), before 2024-08-01
    assert job(root, "o/r1")["window_start"] == "2024-08-01T00:00:00Z"
    assert job(root, "o/r1")["window_end"] == "2025-06-01T00:00:00Z"


def test_p09_review_overflow_is_fetched_by_follow_up_queries(root: Path) -> None:
    reviews: list[tuple[str | None, str, str, str]] = [
        (f"r{i}", "User", "COMMENTED", "2025-01-11T00:00:00Z") for i in range(5)
    ]
    hub = FakeGitHub(
        {"o/r1": FakeRepo(prs=[FakePR(1, "2025-01-10T00:00:00Z", reviews=reviews)])},
        review_page=2,
    )
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, hub, FakeClock().clock())
    assert hub.kinds() == ["licence", "prs", "reviews", "reviews"]
    assert pages(root, "o/r1") == [(0, 0), (1, 0), (1, 1), (1, 2)]
    gp.derive(root, KEY, set(), set())
    jan = {r["month"]: r for r in pq.read_table(root / "derived" / "panel_v1.parquet").to_pylist()}
    assert (jan["2025-01"]["n_reviews"], jan["2025-01"]["reviewers_primary"]) == (5, 5)


def rich_repo() -> FakeRepo:
    """The derive fixture for T1's attribution, reviewer, bot and ghost rules (P-10..P-12, P-17)."""
    return FakeRepo(
        prs=[
            FakePR(
                1,
                "2025-01-10T00:00:00Z",
                author="alice",
                merged="2025-01-11T00:00:00Z",
                merger="bob",
                reviews=[
                    ("bob", "User", "APPROVED", "2025-01-10T12:00:00Z"),
                    ("alice", "User", "COMMENTED", "2025-01-10T13:00:00Z"),
                    ("dependabot[bot]", "Bot", "COMMENTED", "2025-01-10T14:00:00Z"),
                    ("ci-helper", "Bot", "COMMENTED", "2025-01-10T15:00:00Z"),
                    ("carol", "User", "PENDING", "2025-01-10T16:00:00Z"),
                ],
            ),
            FakePR(
                2,
                "2025-01-20T00:00:00Z",
                author="renovate[bot]",
                author_type="Bot",
                merged="2025-01-22T00:00:00Z",
                merger="carol",
            ),
            FakePR(3, "2025-02-05T00:00:00Z", author="agent-x", author_type="Bot"),
            FakePR(
                4,
                "2025-02-06T00:00:00Z",
                author="dave",
                merged="2025-04-01T00:00:00Z",
                merger="erin",
            ),
            FakePR(5, "2024-07-15T00:00:00Z"),
            FakePR(6, "2024-08-10T00:00:00Z", merged="2024-09-01T00:00:00Z", merger="bob"),
            FakePR(7, "2025-06-02T00:00:00Z"),
            FakePR(8, "2025-04-03T00:00:00Z", author="agent-x", author_type="Bot"),
            FakePR(9, "2025-03-15T00:00:00Z", author="agent-x", author_type="Bot"),
            FakePR(
                10,
                "2024-12-01T00:00:00Z",
                author=None,
                merged="2024-12-02T00:00:00Z",
                merger=None,
                reviews=[(None, "User", "APPROVED", "2024-12-01T10:00:00Z")],
            ),
            FakePR(
                11,
                "2024-12-03T00:00:00Z",
                author="alice",
                reviews=[
                    (None, "User", "COMMENTED", "2024-12-03T10:00:00Z"),
                    (None, "User", "APPROVED", "2024-12-03T11:00:00Z"),
                ],
            ),
        ]
    )


def derived(root: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], list[Any]]:
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, FakeGitHub({"o/r1": rich_repo()}), FakeClock().clock())
    gp.derive(root, KEY, {("o/r1", 4)}, {"agent-x"}, "0" * 64)
    panel = pq.read_table(root / "derived" / "panel_v1.parquet").to_pylist()
    sealed = pq.read_table(root / "sealed" / "post_window.parquet").to_pylist()
    elig = pq.read_table(root / "derived" / "eligibility_v1.parquet").to_pylist()
    return {r["month"]: r for r in panel}, {r["month"]: r for r in sealed}, elig


def test_p10_derive_leaves_no_raw_login_in_any_output(root: Path) -> None:
    derived(root)
    assert json.loads((root / gp.DERIVE_MANIFEST).read_text()) == {"agent_logins_sha256": "0" * 64}
    outputs = [*(root / "derived").rglob("*"), *(root / "sealed").rglob("*")]
    files = [p for p in outputs if p.is_file()]
    assert files
    for path in files:
        blob = path.read_bytes()
        cells = json.dumps(pq.read_table(path).to_pylist()) if path.suffix == ".parquet" else ""
        for login in [*LOGINS, "ci-helper", "ghost"]:
            assert login.encode() not in blob, (path, login)
            assert login not in cells, (path, login)


def test_p11_null_logins_become_ghost(root: Path) -> None:
    assert gp.pseudonym(None, KEY) == gp.pseudonym("ghost", KEY)
    assert gp.pseudonym("alice", KEY) == hmac.new(KEY, b"alice", hashlib.sha256).hexdigest()[:16]
    panel, _, _ = derived(root)
    dec = panel["2024-12"]
    # PR 10 (null author) is kept; its null-author review is ghost reviewing ghost, so not counted.
    # PR 11's two null-author reviews are one distinct reviewer, ghost. PR 10's merger is ghost too.
    assert (dec["opened_human"], dec["merged"]) == (2, 1)
    assert (dec["reviewers_primary"], dec["n_reviews"]) == (1, 2)
    assert dec["reviewers_sensitivity"] == 1


def test_p12_without_a_split_no_post_window_outcome_leaves_sealed(root: Path) -> None:
    panel, sealed, elig = derived(root)
    assert sorted(panel) == PRE
    assert sorted(sealed) == POST
    assert all(month < ADOPTION for month in panel)
    assert elig == [{"repo_key": "o/r1", "opened_agent_post": 1}]
    assert pq.read_schema(root / "derived" / "eligibility_v1.parquet").names == [
        "repo_key",
        "opened_agent_post",
    ]
    (root / "split").mkdir()
    with pytest.raises(gp.FailClosedError, match="split"):
        gp.derive(root, KEY, set(), set())


def test_p13_status_prints_counts_mean_page_cost_and_eta_but_no_outcomes(root: Path) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo(prs=window_prs()), "o/r2": FakeRepo()}, page_size=2, cost=3)
    gp.init(root, "pull-1", [cand("o/r1"), cand("o/r2"), cand("o/r3")])
    gp.run(root, hub, FakeClock().clock(), max_points=15)
    text = gp.status(root)
    assert re.search(r"mean cost \(last 20 pages\): 3\.0 points", text)
    assert re.search(r"ETA: \d+\.\d h", text)
    assert "pull pull-1: 3 jobs" in text
    for word in ("merged", "reviewer", "opened", "ttm"):
        assert word not in text


def test_p14_caps_stop_the_run_and_it_resumes(root: Path) -> None:
    hub = FakeGitHub({"o/r1": FakeRepo(prs=window_prs())}, page_size=2)
    clock = FakeClock()
    gp.init(root, "pull-1", [cand("o/r1")])
    result = gp.run(root, hub, clock.clock(), stop_at=START)
    assert (result.requests, result.stopped) == (0, "stop-at")
    result = gp.run(root, hub, clock.clock(), max_points=2)
    assert (result.requests, result.points, result.stopped) == (2, 2, "max-points")
    assert job(root, "o/r1")["status"] in {"todo", "running"}
    gp.run(root, hub, clock.clock())
    assert job(root, "o/r1")["status"] == "done"
    assert pages(root, "o/r1") == [(0, 0), (1, 0), (2, 0), (3, 0)]


def test_p15_each_page_is_gzip_json_whose_sha256_is_in_the_ledger(root: Path) -> None:
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, FakeGitHub({"o/r1": FakeRepo(prs=window_prs())}), FakeClock().clock())
    with ledger(root) as db:
        rows = db.execute("SELECT path, sha256, points_cost FROM pages").fetchall()
    for path, digest, cost in rows:
        raw = (root / path).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest
        assert json.loads(gzip.decompress(raw))["data"]["rateLimit"]["cost"] == cost
    receipts = (root / "github" / "receipts.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(receipts) == len(rows)
    assert set(json.loads(receipts[0])) >= {"repo_key", "page_no", "cost", "remaining", "reset_at"}
    page = root / rows[-1][0]
    page.write_bytes(gzip.compress(b'{"data": {}}'))
    with pytest.raises(gp.FailClosedError, match="sha256"):
        gp.derive(root, KEY, set(), set())


def aidev(path: Path, rows: list[tuple[str, int, str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    urls, numbers, created = zip(*rows, strict=True)
    pq.write_table(
        pa.table(
            {
                "repo_url": [f"https://api.github.com/repos/{u}" for u in urls],
                "number": list(numbers),
                "created_at": list(created),
                "agent": ["Claude_Code"] * len(rows),
            }
        ),
        path,
    )
    return path


def test_p16_step_zero_candidates_follow_t1(tmp_path: Path) -> None:
    rows = [
        ("Own/Keep", 1, "2025-03-02T00:00:00Z"),
        ("Own/Keep", 2, "2025-04-02T00:00:00Z"),
        ("Own/Keep", 3, "2025-05-02T00:00:00Z"),
        ("Own/Keep", 4, "2025-05-03T00:00:00Z"),
        ("Own/Keep", 5, "2025-06-03T00:00:00Z"),
        ("o/two", 1, "2025-03-02T00:00:00Z"),
        ("o/two", 2, "2025-04-02T00:00:00Z"),
        ("o/two", 3, "2025-06-02T00:00:00Z"),
        ("o/two", 4, "2025-06-03T00:00:00Z"),
        ("o/censored", 1, "2024-12-30T00:00:00Z"),
        ("o/censored", 2, "2025-01-02T00:00:00Z"),
        ("o/censored", 3, "2025-01-03T00:00:00Z"),
        ("o/censored", 4, "2025-02-03T00:00:00Z"),
        ("o/late", 1, "2025-06-02T00:00:00Z"),
        ("o/late", 2, "2025-07-02T00:00:00Z"),
        ("o/late", 3, "2025-07-03T00:00:00Z"),
        ("o/late", 4, "2025-07-04T00:00:00Z"),
    ]
    found, counts = gp.candidates(aidev(tmp_path / "all_pull_request.parquet", rows))
    assert found == [
        gp.Candidate(repo_key="own/keep", owner="own", name="keep", adoption="2025-03")
    ]
    assert counts == {"meet": 2, "left_censored": 1, "candidates": 1}


def test_p17_derive_applies_t1_attribution_reviewer_and_bot_rules(root: Path) -> None:
    panel, sealed, _ = derived(root)
    jan, feb, sep = panel["2025-01"], panel["2025-02"], panel["2024-09"]
    assert jan == {
        "repo_key": "o/r1",
        "month": "2025-01",
        "opened_human": 2,
        "opened_agent": 0,
        "merged": 2,
        "median_ttm_h": 36.0,
        "reviewers_primary": 1,
        "reviewers_sensitivity": 2,
        "n_reviews": 1,
        "opened_human_nobot": 1,
        "merged_nobot": 1,
        "median_ttm_h_nobot": 24.0,
    }
    assert (feb["opened_human"], feb["opened_agent"], feb["merged"]) == (0, 2, 0)
    assert feb["median_ttm_h"] is None
    assert (sep["merged"], sep["median_ttm_h"], sep["opened_human"]) == (1, 528.0, 0)
    assert (sep["reviewers_primary"], sep["reviewers_sensitivity"]) == (0, 1)
    assert "2024-08" not in panel  # the extra month's own outcomes are not used
    assert (sealed["2025-03"]["opened_agent"], sealed["2025-04"]["opened_agent"]) == (1, 1)
    assert (sealed["2025-04"]["merged"], sealed["2025-04"]["median_ttm_h"]) == (1, 1296.0)
    total = sum(r["opened_human"] + r["opened_agent"] for r in [*panel.values(), *sealed.values()])
    assert total == 8  # PRs 5 and 7 fall outside the window; PR 6 opened in the extra month


def test_p18_the_cli_fails_closed_without_its_secrets(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("BINDLINE_DATA", str(root))
    monkeypatch.delenv("BINDLINE_GH_TOKEN", raising=False)
    monkeypatch.delenv("BINDLINE_PULL_KEY", raising=False)
    gp.init(root, "pull-1", [cand("o/r1")])
    assert gp.main(["run"]) == 2
    assert "BINDLINE_GH_TOKEN" in capsys.readouterr().err
    assert gp.main(["derive"]) == 2
    assert "BINDLINE_PULL_KEY" in capsys.readouterr().err
    monkeypatch.setenv("BINDLINE_PULL_KEY", "short")
    assert gp.main(["derive"]) == 2
    assert gp.main(["status"]) == 0
    assert "pull pull-1: 1 jobs" in capsys.readouterr().out
    with pytest.raises(gp.FailClosedError, match="already"):
        gp.init(root, "pull-2", [cand("o/r2")])


def full_pull(root: Path) -> FakeGitHub:
    hub = FakeGitHub({"o/r1": FakeRepo(prs=window_prs())}, page_size=2)
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, hub, FakeClock().clock())
    return hub


def test_p19_a_second_run_reset_or_derive_refuses_while_the_lock_is_held(root: Path) -> None:
    hub = full_pull(root)
    calls: list[Callable[[], object]] = [
        lambda: gp.run(root, hub, FakeClock().clock()),
        lambda: gp.reset(root, ["o/r1"], START),
        lambda: gp.derive(root, KEY, set(), set()),
    ]
    for call in calls:
        with gp.exclusive(root), pytest.raises(gp.FailClosedError, match=r"run\.lock"):
            call()
    assert gp.run(root, hub, FakeClock().clock()).requests == 0  # the lock is free again


def test_p20_verify_lists_pages_that_are_missing_or_changed(root: Path) -> None:
    full_pull(root)
    assert gp.verify(root) == []
    with ledger(root) as db:
        rows = db.execute("SELECT page_no, part, path FROM pages ORDER BY page_no, part").fetchall()
    (root / rows[1][2]).write_bytes(gzip.compress(b'{"data": {}}'))
    (root / rows[2][2]).unlink()
    assert gp.verify(root) == [
        ("o/r1", rows[1][0], rows[1][1], "sha256 mismatch"),
        ("o/r1", rows[2][0], rows[2][1], "missing"),
    ]


def test_p21_reset_sets_a_repository_aside_and_the_next_run_pulls_it_again(root: Path) -> None:
    hub = full_pull(root)
    with ledger(root) as db:
        (path,) = db.execute("SELECT path FROM pages WHERE page_no = 2").fetchone()
    (root / path).write_bytes(b"changed")
    assert gp.reset(root, ["o/r1"], START) == 4
    assert pages(root, "o/r1") == []
    moved = sorted(p.name for p in (root / "github" / "quarantine").rglob("*.json.gz"))
    assert moved == [f"p{n:05d}-000.json.gz" for n in range(4)]
    reset_job = job(root, "o/r1")
    assert (reset_job["phase"], reset_job["status"], reset_job["cursor"]) == (
        "licence",
        "todo",
        None,
    )
    gp.run(root, hub, FakeClock().clock())
    assert pages(root, "o/r1") == [(0, 0), (1, 0), (2, 0), (3, 0)]
    assert gp.verify(root) == []
    gp.derive(root, KEY, set(), set())
    with pytest.raises(gp.FailClosedError, match="no job"):
        gp.reset(root, ["o/missing"], START)


def test_p22_status_eta_uses_the_measured_page_rate_when_slower_than_the_points(root: Path) -> None:
    clock = FakeClock()
    keys = [f"o/r{n}" for n in range(1, 6)]
    hub = FakeGitHub(
        {k: FakeRepo(prs=window_prs() if k == "o/r1" else []) for k in keys}, page_size=2
    )

    def slow(body: bytes) -> gp.Response:
        clock.t += timedelta(seconds=4)
        return hub(body)

    gp.init(root, "pull-1", [cand(k) for k in keys])
    gp.run(root, slow, clock.clock(), max_points=7)
    text = gp.status(root)
    found = re.search(
        r"ETA: (\d+\.\d) h for ~(\d+) pages at 900 pages/h"
        r" \(measured 900 pages/h; points allow 5000 pages/h",
        text,
    )
    assert found, text
    assert float(found[1]) == round(int(found[2]) / 900, 1)


def test_p23_a_listed_login_counts_only_for_a_bot_account(root: Path) -> None:
    """S34-F9 (A-33): a `User` with a login on the list is a human author and a counted reviewer."""
    review: list[tuple[str | None, str, str, str]] = [
        ("agent-x", "User", "APPROVED", "2025-01-11T00:00:00Z")
    ]
    prs = [
        FakePR(1, "2025-01-10T00:00:00Z", author="agent-x"),
        FakePR(2, "2025-01-12T00:00:00Z", author="agent-x", author_type="Bot"),
        FakePR(3, "2025-01-14T00:00:00Z", author="alice", reviews=review),
        FakePR(4, "2025-01-16T00:00:00Z", reviews=[("agent-x", "Bot", *review[0][2:])]),
    ]
    gp.init(root, "pull-1", [cand("o/r1")])
    gp.run(root, FakeGitHub({"o/r1": FakeRepo(prs=prs)}), FakeClock().clock())
    gp.derive(root, KEY, set(), {"agent-x"})
    jan = pq.read_table(root / "derived" / "panel_v1.parquet").to_pylist()[4]
    assert (jan["month"], jan["opened_human"], jan["opened_agent"]) == ("2025-01", 3, 1)
    assert (jan["reviewers_primary"], jan["n_reviews"]) == (1, 1)
