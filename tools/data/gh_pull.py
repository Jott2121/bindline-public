"""Resumable GitHub reviewer pull for T1's field panel (plan §4.3, §4.5; T1 Data; W1-26).

Commands (data root: `--data-root` or `$BINDLINE_DATA`):
- `init --pull-id ID`: T1's step-0 candidates from the pinned AIDev `all_pull_request`, seeded as
  jobs in `github/pull.sqlite` with the window a_r-7 to a_r+2. It refuses a ledger that has jobs.
- `run`: the licence phase for every candidate, then PR pages with their reviews for those that
  pass. Requests are serial. Each page is written atomically as gzip JSON, then its SHA-256 and the
  new cursor are committed in one SQLite transaction, so a kill at any point resumes from the last
  committed cursor. Caps: `--max-hours`, `--max-points`, `--stop-at`. The token comes only from
  `$BINDLINE_GH_TOKEN`.
- `status`: counts by phase and status, the mean cost of the last 20 pages and an ETA from the
  slower of the measured page rate and the points budget. Never an outcome.
- `verify`: list every page whose file is missing or no longer matches its ledger SHA-256.
- `reset REPO_KEY...`: move those repositories' raw pages to `github/quarantine/`, drop their
  ledger rows and queue them from the licence phase again.
- `derive`: per repository-month counts. Bot flags are computed from the raw logins, then every
  login becomes HMAC-SHA-256 under `$BINDLINE_PULL_KEY` (a null login is `ghost` first). A login on
  `agent_logins.txt` counts only for a `__typename == Bot` account (S34-F9). Pre-window
  months go to `derived/`; month a_r and later go to `sealed/`. The one post-window number in
  `derived/` is each repository's count of agent PRs opened (T1 eligibility step 5). It refuses
  while `split/` exists: moving dev repositories' rows out of `sealed/` is week-2 work.

`run`, `reset` and `derive` hold `github/run.lock`, so a second one refuses instead of racing the
ledger. Exit 0 ok, 1 `verify` found pages to reset, 2 fail closed. Data never enters git.
"""

import argparse
import fcntl
import gzip
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence, Set
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

if not __package__:  # run as `python tools/data/gh_pull.py`: make `tools` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.data import licence_fetch

REPO = Path(__file__).resolve().parents[2]
DESCRIPTION = "Resumable GitHub reviewer pull for T1: exit 0 ok, 2 fail closed."
ENDPOINT = "https://api.github.com/graphql"
AIDEV_MANIFEST = REPO / "data-manifests" / "aidev.json"
AGENT_LOGINS = REPO / "data-manifests" / "agent_logins.txt"
DERIVE_MANIFEST = "derived/manifest.json"  # the SHA-256 of the login list derive used

LAST_MONTH = "2025-07"  # T1: the post-window ends by 2025-07
LEFT_CENSORED = "2024-12"  # T1: AIDev's first month of coverage
PRE_MONTHS, POST_MONTHS, EXTRA_MONTHS = 6, 2, 1
MIN_POST_AGENT_PRS = 3
MAX_ATTEMPTS = 8
BACKOFF_BASE, BACKOFF_CAP = 60.0, 1800.0
HTTP_OK, HTTP_UNAUTHORIZED = 200, 401
COUNTED_STATES = frozenset({"APPROVED", "CHANGES_REQUESTED", "COMMENTED", "DISMISSED"})
GHOST = "ghost"
MIN_KEY_BYTES = 32
RECENT_PAGES = 20
RATE_PAGES = 200  # the measured page rate uses the newest 200 pages
NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")

PR_QUERY = """query($owner: String!, $name: String!, $after: String) {
  rateLimit { limit cost remaining resetAt }
  repository(owner: $owner, name: $name) {
    isFork isArchived licenseInfo { spdxId }
    pullRequests(first: 50, after: $after, orderBy: {field: CREATED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes { number createdAt mergedAt closedAt
        author { login __typename }  mergedBy { login __typename }
        reviews(first: 50) { totalCount pageInfo { hasNextPage endCursor }
          nodes { author { login __typename } state submittedAt } } } } } }"""

REVIEWS_QUERY = """query($owner: String!, $name: String!, $number: Int!, $after: String) {
  rateLimit { limit cost remaining resetAt }
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) { number
      reviews(first: 100, after: $after) { pageInfo { hasNextPage endCursor }
        nodes { author { login __typename } state submittedAt } } } } }"""

LEDGER_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
  repo_key TEXT PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL, adoption TEXT NOT NULL,
  phase TEXT NOT NULL, window_start TEXT NOT NULL, window_end TEXT NOT NULL, status TEXT NOT NULL,
  cursor TEXT, pages INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT, updated_utc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pages(
  repo_key TEXT NOT NULL, page_no INTEGER NOT NULL, part INTEGER NOT NULL, sha256 TEXT NOT NULL,
  path TEXT NOT NULL, points_cost INTEGER NOT NULL, fetched_utc TEXT NOT NULL,
  PRIMARY KEY(repo_key, page_no, part));
CREATE TABLE IF NOT EXISTS licences(
  repo_key TEXT PRIMARY KEY, is_fork INTEGER NOT NULL, is_archived INTEGER NOT NULL, spdx TEXT,
  allowed INTEGER NOT NULL, fetched_utc TEXT NOT NULL);
"""

COUNT_COLUMNS = (
    "opened_human",
    "opened_agent",
    "merged",
    "reviewers_primary",
    "reviewers_sensitivity",
    "n_reviews",
    "opened_human_nobot",
    "merged_nobot",
)
PANEL_SCHEMA = pa.schema(
    [
        ("repo_key", pa.string()),
        ("month", pa.string()),
        *[(c, pa.int64()) for c in COUNT_COLUMNS],
        ("median_ttm_h", pa.float64()),
        ("median_ttm_h_nobot", pa.float64()),
    ]
)
ELIGIBILITY_SCHEMA = pa.schema([("repo_key", pa.string()), ("opened_agent_post", pa.int64())])

Doc = dict[str, Any]


class FailClosedError(Exception):
    """An input, a secret or the ledger is unusable: exit 2."""


class _StopError(Exception):
    """A cap was reached; the run ends and stays resumable."""


class _GoneError(Exception):
    """The repository did not resolve."""


class _ExhaustedError(Exception):
    """A request failed MAX_ATTEMPTS times; the job is marked failed and stays resumable."""


@dataclass(frozen=True)
class Response:
    status: int
    headers: Mapping[str, str]
    body: bytes


Transport = Callable[[bytes], Response]


@dataclass(frozen=True)
class Clock:
    now: Callable[[], datetime]
    sleep: Callable[[float], None]
    jitter: Callable[[], float]  # in [0, 1)


@dataclass(frozen=True)
class Candidate:
    repo_key: str
    owner: str
    name: str
    adoption: str  # a_r, YYYY-MM


@dataclass
class RunResult:
    requests: int = 0
    points: int = 0
    stopped: str = ""


def after_page_write() -> None:
    """Called after a page's files are written and before they are committed; tests replace it."""


def month_index(text: str) -> int:
    return int(text[:4]) * 12 + int(text[5:7]) - 1


def month_text(index: int) -> str:
    year, month = divmod(index, 12)
    return f"{year:04d}-{month + 1:02d}"


def _month_start(index: int) -> str:
    return f"{month_text(index)}-01T00:00:00Z"


def _iso(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _instant(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)


def repo_key(url: str) -> str:
    """The lower-cased owner/name of an AIDev `repo_url` (T1 Windows)."""
    return url.split("/repos/", 1)[1].lower()


def pseudonym(login: str | None, key: bytes) -> str:
    """HMAC-SHA-256 of the login under the pull key, 16 hex; a null login is `ghost` first."""
    return hmac.new(key, (login or GHOST).encode(), hashlib.sha256).hexdigest()[:16]


def candidates(table: Path) -> tuple[list[Candidate], dict[str, int]]:
    """T1 step 0: post-window inside AIDev's span, >= 3 agent PRs opened in it, a_r not 2024-12."""
    columns = pq.read_table(table, columns=["repo_url", "created_at"]).to_pydict()
    months: dict[str, list[int]] = defaultdict(list)
    for url, created in zip(columns["repo_url"], columns["created_at"], strict=True):
        months[repo_key(url)].append(month_index(str(created)))
    last, censored = month_index(LAST_MONTH), month_index(LEFT_CENSORED)
    meet, left, found = 0, 0, []
    for key in sorted(months):
        adoption = min(months[key])
        post = sum(adoption < m <= adoption + POST_MONTHS for m in months[key])
        if adoption + POST_MONTHS > last or post < MIN_POST_AGENT_PRS:
            continue
        meet += 1
        if adoption == censored:
            left += 1
            continue
        owner, name = key.split("/", 1)
        found.append(Candidate(key, owner, name, month_text(adoption)))
    return found, {"meet": meet, "left_censored": left, "candidates": len(found)}


def _ledger(root: Path, *, create: bool = False) -> sqlite3.Connection:
    path = root / "github" / "pull.sqlite"
    if not create and not path.is_file():
        raise FailClosedError(f"no pull ledger at {path}; run init first")
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(LEDGER_SCHEMA)
    return db


def _meta(db: sqlite3.Connection, key: str) -> str:
    row = db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return "" if row is None else str(row[0])


def init(root: Path, pull_id: str, found: Sequence[Candidate]) -> int:
    """Seed one licence-phase job per candidate. Returns the number of jobs."""
    if not NAME.fullmatch(pull_id):
        raise FailClosedError(f"pull id {pull_id!r} must match {NAME.pattern}")
    for c in found:
        names = (c.owner, c.name)
        if not all(NAME.fullmatch(n) for n in names) or {".", ".."} & set(names):
            raise FailClosedError(f"unusable repository name {c.repo_key!r}")
    with closing(_ledger(root, create=True)) as db:
        if db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]:
            raise FailClosedError("the ledger already has jobs; a new pull needs a new data root")
        now = _iso(datetime.now(UTC))
        rows = [
            (
                c.repo_key,
                c.owner,
                c.name,
                c.adoption,
                "licence",
                _month_start(month_index(c.adoption) - PRE_MONTHS - EXTRA_MONTHS),
                _month_start(month_index(c.adoption) + POST_MONTHS + 1),
                "todo",
                now,
            )
            for c in found
        ]
        with db:
            db.executemany(
                "INSERT INTO meta(key, value) VALUES (?, ?)",
                [("pull_id", pull_id), ("created_utc", now)],
            )
            db.executemany(
                "INSERT INTO jobs(repo_key, owner, name, adoption, phase, window_start,"
                " window_end, status, updated_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
    return len(rows)


@dataclass
class _Caps:
    started: datetime
    max_hours: float | None
    max_points: int | None
    stop_at: datetime | None

    def check(self, now: datetime, points: int) -> None:
        self.check_time(now)
        if self.max_points is not None and points >= self.max_points:
            raise _StopError("max-points")

    def check_time(self, instant: datetime) -> None:
        if self.stop_at is not None and instant >= self.stop_at:
            raise _StopError("stop-at")
        if self.max_hours is not None and instant - self.started >= timedelta(hours=self.max_hours):
            raise _StopError("max-hours")


@dataclass
class _Session:
    root: Path
    db: sqlite3.Connection
    transport: Transport
    clock: Clock
    caps: _Caps
    pull_id: str
    result: RunResult = field(default_factory=RunResult)

    def job(self, key: str) -> None:
        row = self.db.execute("SELECT * FROM jobs WHERE repo_key = ?", (key,)).fetchone()
        try:
            if row["phase"] == "licence":
                self._licence(row)
            else:
                self._prs(row)
        except _GoneError as gone:
            self._set(key, "gone", str(gone))
        except _ExhaustedError as exhausted:
            self._set(key, "failed", str(exhausted), attempts=MAX_ATTEMPTS)

    def _set(self, key: str, status: str, error: str, *, attempts: int = 0) -> None:
        with self.db:
            self.db.execute(
                "UPDATE jobs SET status = ?, last_error = ?, attempts = ?, updated_utc = ?"
                " WHERE repo_key = ?",
                (status, error, attempts, self._now(), key),
            )

    def _now(self) -> str:
        return _iso(self.clock.now())

    def _licence(self, row: sqlite3.Row) -> None:
        doc = self._request(licence_fetch.QUERY, {"owner": row["owner"], "name": row["name"]})
        found = licence_fetch.parse(doc["data"])
        if found is None:
            raise _GoneError("the repository did not resolve")
        written = [self._write(row, 0, 0, doc)]
        after_page_write()
        passed = licence_fetch.passes(found)
        with self.db:
            self._commit_pages(written, doc)
            self.db.execute(
                "INSERT OR REPLACE INTO licences VALUES (?, ?, ?, ?, ?, ?)",
                (
                    row["repo_key"],
                    int(found.is_fork),
                    int(found.is_archived),
                    found.spdx,
                    int(licence_fetch.allowed(found.spdx)),
                    self._now(),
                ),
            )
            self.db.execute(
                "UPDATE jobs SET phase = ?, status = ?, pages = pages + 1, attempts = 0,"
                " last_error = NULL, updated_utc = ? WHERE repo_key = ?",
                (
                    "prs" if passed else "licence",
                    "todo" if passed else "done",
                    self._now(),
                    row["repo_key"],
                ),
            )
        self._receipts(written, [doc])

    def _prs(self, row: sqlite3.Row) -> None:
        key, cursor = row["repo_key"], row["cursor"]
        self._set(key, "running", "")
        while True:
            page_no = (
                1
                + self.db.execute(
                    "SELECT COALESCE(MAX(page_no), 0) FROM pages WHERE repo_key = ?", (key,)
                ).fetchone()[0]
            )
            variables = {"owner": row["owner"], "name": row["name"], "after": cursor}
            doc = self._request(PR_QUERY, variables)
            prs = doc["data"]["repository"]["pullRequests"]
            parts = [doc]
            for node in prs["nodes"]:
                if row["window_start"] <= node["createdAt"] < row["window_end"]:
                    parts.extend(self._review_pages(row, node))
            written = [self._write(row, page_no, n, part) for n, part in enumerate(parts)]
            after_page_write()
            nodes, info = prs["nodes"], prs["pageInfo"]
            done = (
                not info["hasNextPage"] or not nodes or nodes[-1]["createdAt"] < row["window_start"]
            )
            cursor = info["endCursor"]
            with self.db:
                self._commit_pages(written, parts[-1])
                self.db.execute(
                    "UPDATE jobs SET cursor = ?, status = ?, pages = pages + 1, attempts = 0,"
                    " last_error = NULL, updated_utc = ? WHERE repo_key = ?",
                    (cursor, "done" if done else "running", self._now(), key),
                )
            self._receipts(written, parts)
            if done:
                return

    def _review_pages(self, row: sqlite3.Row, node: Doc) -> list[Doc]:
        """Follow-up pages for a PR whose reviews overflow the first page."""
        out: list[Doc] = []
        info = node["reviews"]["pageInfo"]
        while info["hasNextPage"]:
            variables = {
                "owner": row["owner"],
                "name": row["name"],
                "number": node["number"],
                "after": info["endCursor"],
            }
            doc = self._request(REVIEWS_QUERY, variables)
            pull = doc["data"]["repository"].get("pullRequest")
            if pull is None:
                raise _ExhaustedError(f"pull request {node['number']} vanished during its reviews")
            out.append(doc)
            info = pull["reviews"]["pageInfo"]
        return out

    def _request(self, query: str, variables: Mapping[str, Any]) -> Doc:
        body = json.dumps({"query": query, "variables": variables}).encode()
        error = ""
        for attempt in range(MAX_ATTEMPTS):
            self.caps.check(self.clock.now(), self.result.points)
            response = self.transport(body)
            self.result.requests += 1
            doc, retry_after, error = _classify(response)
            if doc is not None:
                rate = doc["data"].get("rateLimit") or {}
                self.result.points += int(rate.get("cost") or 0)
                self._throttle(rate)
                if doc["data"].get("repository") is None:
                    raise _GoneError(error or "the repository did not resolve")
                return doc
            if attempt + 1 < MAX_ATTEMPTS:
                self._sleep(retry_after if retry_after is not None else self._backoff(attempt))
        raise _ExhaustedError(f"{MAX_ATTEMPTS} attempts failed; last: {error}")

    def _backoff(self, attempt: int) -> float:
        return min(BACKOFF_CAP, BACKOFF_BASE * (1 << attempt) * (1 + 0.1 * self.clock.jitter()))

    def _throttle(self, rate: Mapping[str, Any]) -> None:
        cost, remaining, reset = rate.get("cost"), rate.get("remaining"), rate.get("resetAt")
        if isinstance(cost, int) and isinstance(remaining, int) and reset and remaining < 3 * cost:
            seconds = (_instant(reset) - self.clock.now()).total_seconds() + 1
            if seconds > 0:
                self._sleep(seconds)

    def _sleep(self, seconds: float) -> None:
        self.caps.check_time(self.clock.now() + timedelta(seconds=seconds))
        self.clock.sleep(seconds)

    def _write(self, row: sqlite3.Row, page_no: int, part: int, doc: Doc) -> tuple[Any, ...]:
        rel = Path("github", "raw", self.pull_id, row["owner"], row["name"])
        rel /= f"p{page_no:05d}-{part:03d}.json.gz"
        blob = gzip.compress(json.dumps(doc, sort_keys=True).encode(), mtime=0)
        _atomic_write(self.root / rel, blob)
        cost = int((doc["data"].get("rateLimit") or {}).get("cost") or 0)
        digest = hashlib.sha256(blob).hexdigest()
        return (row["repo_key"], page_no, part, digest, str(rel), cost, self._now())

    def _commit_pages(self, written: list[tuple[Any, ...]], last: Doc) -> None:
        self.db.executemany("INSERT INTO pages VALUES (?, ?, ?, ?, ?, ?, ?)", written)
        limit = (last["data"].get("rateLimit") or {}).get("limit")
        if isinstance(limit, int):
            self.db.execute("INSERT OR REPLACE INTO meta VALUES ('limit', ?)", (str(limit),))

    def _receipts(self, written: list[tuple[Any, ...]], docs: list[Doc]) -> None:
        """One JSONL line per stored page: its points, the points remaining and the reset time."""
        with (self.root / "github" / "receipts.jsonl").open("a", encoding="utf-8") as out:
            for (key, page_no, part, _digest, _path, cost, fetched), doc in zip(
                written, docs, strict=True
            ):
                rate = doc["data"].get("rateLimit") or {}
                line = {
                    "utc": fetched,
                    "repo_key": key,
                    "page_no": page_no,
                    "part": part,
                    "cost": cost,
                    "remaining": rate.get("remaining"),
                    "reset_at": rate.get("resetAt"),
                    "limit": rate.get("limit"),
                }
                out.write(json.dumps(line, sort_keys=True) + "\n")


def _classify(response: Response) -> tuple[Doc | None, float | None, str]:
    """(document if usable, retry-after seconds if given, error text)."""
    if response.status == HTTP_UNAUTHORIZED:
        raise FailClosedError("GitHub refused the token (HTTP 401)")
    headers = {k.lower(): v for k, v in response.headers.items()}
    retry_after = _seconds(headers.get("retry-after"))
    if response.status != HTTP_OK:
        return None, retry_after, f"HTTP {response.status}"
    try:
        doc = json.loads(response.body)
    except json.JSONDecodeError:
        return None, None, "HTTP 200 with malformed JSON"
    errors = doc.get("errors") or []
    text = "; ".join(f"{e.get('type')}: {e.get('message')}" for e in errors)
    if not isinstance(doc.get("data"), dict):
        return None, retry_after, text or "no data"
    if errors and not all(e.get("type") == "NOT_FOUND" for e in errors):
        return None, retry_after, text
    return doc, None, text


def _seconds(value: str | None) -> float | None:
    return float(value) if value is not None and value.strip().isdigit() else None


def _atomic_write(path: Path, blob: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("wb") as handle:
        handle.write(blob)
        handle.flush()
        os.fsync(handle.fileno())
    temp.replace(path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


@contextmanager
def exclusive(root: Path) -> Iterator[None]:
    """Hold `github/run.lock`; a second `run`, `reset` or `derive` refuses instead of racing."""
    path = root / "github" / "run.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise FailClosedError(
                f"another gh_pull.py run, reset or derive holds {path}; check with"
                " `pgrep -fl gh_pull.py` and wait for it to end"
            ) from None
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def run(  # noqa: PLR0913 - the caps are the plan's CLI flags
    root: Path,
    transport: Transport,
    clock: Clock,
    *,
    max_hours: float | None = None,
    max_points: int | None = None,
    stop_at: datetime | None = None,
    retry_failed: bool = False,
) -> RunResult:
    """The licence phase for every candidate, then PR pages for those that pass, until capped."""
    with exclusive(root), closing(_ledger(root)) as db:
        caps = _Caps(clock.now(), max_hours, max_points, stop_at)
        session = _Session(root, db, transport, clock, caps, _meta(db, "pull_id"))
        if retry_failed:
            with db:
                db.execute("UPDATE jobs SET status = 'todo', attempts = 0 WHERE status = 'failed'")
        try:
            for phase in ("licence", "prs"):
                keys = db.execute(
                    "SELECT repo_key FROM jobs WHERE phase = ? AND status IN ('todo', 'running')"
                    " ORDER BY repo_key",
                    (phase,),
                ).fetchall()
                for (key,) in keys:
                    session.job(key)
        except _StopError as stop:
            session.result.stopped = str(stop)
    return session.result


def status(root: Path) -> str:
    """Counts by phase and status, mean page cost and an ETA. No outcome is ever printed."""
    with closing(_ledger(root)) as db:
        counts: dict[tuple[str, str], int] = defaultdict(int)
        for phase, state, n in db.execute("SELECT phase, status, COUNT(*) FROM jobs GROUP BY 1, 2"):
            counts[phase, state] = n
        stored, points = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(points_cost), 0) FROM pages"
        ).fetchone()
        recent = [
            c
            for (c,) in db.execute(
                "SELECT points_cost FROM pages ORDER BY fetched_utc DESC, rowid DESC LIMIT ?",
                (RECENT_PAGES,),
            )
        ]
        finished, finished_pages = db.execute(
            "SELECT COUNT(DISTINCT j.repo_key), COUNT(p.page_no) FROM jobs j JOIN pages p"
            " ON p.repo_key = j.repo_key AND p.page_no >= 1"
            " WHERE j.phase = 'prs' AND j.status = 'done'"
        ).fetchone()
        limit = int(_meta(db, "limit") or 0)
        times = [
            _instant(u)
            for (u,) in db.execute(
                "SELECT fetched_utc FROM pages ORDER BY fetched_utc DESC, rowid DESC LIMIT ?",
                (RATE_PAGES,),
            )
        ]
        lines = [
            f"pull {_meta(db, 'pull_id')}: {sum(counts.values())} jobs",
            "licence phase: {} todo, {} running, {} excluded, {} gone, {} failed; {} passed".format(
                counts["licence", "todo"],
                counts["licence", "running"],
                counts["licence", "done"],
                counts["licence", "gone"],
                counts["licence", "failed"],
                sum(n for (phase, _), n in counts.items() if phase == "prs"),
            ),
            "PR phase: {} todo, {} running, {} done, {} gone, {} failed".format(
                *(counts["prs", s] for s in ("todo", "running", "done", "gone", "failed"))
            ),
            f"pages stored: {stored}, points used: {points}",
        ]
        failures = db.execute(
            "SELECT repo_key, status, last_error FROM jobs WHERE status IN ('gone', 'failed')"
            " ORDER BY repo_key LIMIT 20"
        ).fetchall()
    if not recent:
        return "\n".join([*lines, "mean cost (last 20 pages): none yet", "ETA: unknown"])
    mean = sum(recent) / len(recent)
    per_repo = finished_pages / finished if finished else 1.0
    left = (
        counts["licence", "todo"]
        + counts["licence", "running"]
        + (counts["prs", "todo"] + counts["prs", "running"]) * per_repo
    )
    basis = f"{finished} finished repositories" if finished else "none finished: a lower bound"
    lines.append(f"mean cost (last {RECENT_PAGES} pages): {mean:.1f} points")
    span_h = (times[0] - times[-1]).total_seconds() / 3600 if len(times) > 1 else 0.0
    measured = (len(times) - 1) / span_h if span_h > 0 else None
    allowed = limit / mean if limit and mean else None
    speeds = [s for s in (measured, allowed) if s]
    if speeds:
        speed = min(speeds)
        lines.append(
            f"ETA: {left / speed:.1f} h for ~{left:.0f} pages at {speed:.0f} pages/h"
            f" (measured {_rate(measured)}; points allow {_rate(allowed)};"
            f" pages per repository from {basis})"
        )
    else:
        lines.append("ETA: unknown (no rate seen yet)")
    lines += [f"{k} {s}: {e}" for k, s, e in failures]
    return "\n".join(lines)


def _rate(pages_per_hour: float | None) -> str:
    return f"{pages_per_hour:.0f} pages/h" if pages_per_hour else "not yet"


def verify(root: Path) -> list[tuple[str, int, int, str]]:
    """(repository, page, part, reason) for every page whose file is missing or has changed."""
    bad: list[tuple[str, int, int, str]] = []
    with closing(_ledger(root)) as db:
        rows = db.execute(
            "SELECT repo_key, page_no, part, sha256, path FROM pages ORDER BY 1, 2, 3"
        ).fetchall()
    for key, page_no, part, digest, rel in rows:
        path = root / rel
        if not path.is_file():
            bad.append((key, page_no, part, "missing"))
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            bad.append((key, page_no, part, "sha256 mismatch"))
    return bad


def reset(root: Path, keys: Sequence[str], now: datetime) -> int:
    """Set the repositories' raw pages aside in `github/quarantine/` and queue them again.

    Each repository goes back to the licence phase with no pages and no cursor, so the next `run`
    pulls it again from the start. Returns the number of page files moved.
    """
    moved = 0
    stamp = _iso(now).replace(":", "")
    with exclusive(root), closing(_ledger(root)) as db:
        pull_id = _meta(db, "pull_id")
        for key in keys:
            row = db.execute("SELECT owner, name FROM jobs WHERE repo_key = ?", (key,)).fetchone()
            if row is None:
                raise FailClosedError(f"no job for {key!r}")
            source = root / "github" / "raw" / pull_id / row["owner"] / row["name"]
            target = root / "github" / "quarantine" / stamp / pull_id / row["owner"] / row["name"]
            if target.exists():
                raise FailClosedError(f"{target} exists; reset {key!r} again in a second")
            if source.is_dir():
                target.parent.mkdir(parents=True, exist_ok=True)
                source.replace(target)
                moved += sum(1 for _ in target.glob("*.json.gz"))
            with db:
                db.execute("DELETE FROM pages WHERE repo_key = ?", (key,))
                db.execute("DELETE FROM licences WHERE repo_key = ?", (key,))
                db.execute(
                    "UPDATE jobs SET phase = 'licence', status = 'todo', cursor = NULL, pages = 0,"
                    " attempts = 0, last_error = ?, updated_utc = ? WHERE repo_key = ?",
                    (f"reset {stamp}", _iso(now), key),
                )
    return moved


@dataclass
class _Month:
    opened_human: int = 0
    opened_agent: int = 0
    opened_human_nobot: int = 0
    ttm: list[float] = field(default_factory=list)
    ttm_nobot: list[float] = field(default_factory=list)
    reviewers: set[str] = field(default_factory=set)
    mergers: set[str] = field(default_factory=set)
    n_reviews: int = 0

    def row(self, key: str, month: int) -> dict[str, Any]:
        return {
            "repo_key": key,
            "month": month_text(month),
            "opened_human": self.opened_human,
            "opened_agent": self.opened_agent,
            "merged": len(self.ttm),
            "median_ttm_h": statistics.median(self.ttm) if self.ttm else None,
            "reviewers_primary": len(self.reviewers),
            "reviewers_sensitivity": len(self.reviewers | self.mergers),
            "n_reviews": self.n_reviews,
            "opened_human_nobot": self.opened_human_nobot,
            "merged_nobot": len(self.ttm_nobot),
            "median_ttm_h_nobot": statistics.median(self.ttm_nobot) if self.ttm_nobot else None,
        }


@dataclass(frozen=True)
class _Rules:
    key: bytes
    agent_prs: Set[tuple[str, int]]
    agent_logins: Set[str]

    def listed(self, actor: Mapping[str, Any] | None) -> bool:
        """A login on the committed list, held by a `__typename == Bot` account (S34-F9, A-33)."""
        return (
            actor is not None
            and actor.get("__typename") == "Bot"
            and actor.get("login") in self.agent_logins
        )

    def is_bot(self, actor: Mapping[str, Any] | None) -> bool:
        """T1: `__typename == Bot`, a login ending in `[bot]`, or a login on the committed list."""
        if actor is None:
            return False
        login = actor.get("login") or ""
        return actor.get("__typename") == "Bot" or login.endswith("[bot]") or self.listed(actor)


def _verified_pages(root: Path, db: sqlite3.Connection, key: str) -> Iterator[tuple[int, int, Doc]]:
    rows = db.execute(
        "SELECT page_no, part, sha256, path FROM pages WHERE repo_key = ? ORDER BY page_no, part",
        (key,),
    ).fetchall()
    for page_no, part, digest, rel in rows:
        blob = (root / rel).read_bytes()
        if hashlib.sha256(blob).hexdigest() != digest:
            raise FailClosedError(  # no path: it holds the repository's owner/name
                f"sha256 mismatch for page {page_no} part {part}: the raw page changed"
            )
        yield page_no, part, json.loads(gzip.decompress(blob))


def _pull_requests(pages: Iterator[tuple[int, int, Doc]]) -> dict[int, Doc]:
    prs: dict[int, Doc] = {}
    for page_no, part, doc in pages:
        repo = doc["data"]["repository"]
        if page_no == 0:
            continue
        if part == 0:
            for node in repo["pullRequests"]["nodes"]:
                prs[node["number"]] = {**node, "reviews": list(node["reviews"]["nodes"])}
        else:
            pull = repo["pullRequest"]
            prs[pull["number"]]["reviews"].extend(pull["reviews"]["nodes"])
    return prs


def _hours(start: str, end: str) -> float:
    return (_instant(end) - _instant(start)).total_seconds() / 3600


def _months(job: sqlite3.Row, prs: Mapping[int, Doc], rules: _Rules) -> dict[int, _Month]:
    """Per-month counts over months a_r-6 to a_r+2 for PRs created inside the pull window."""
    adoption = month_index(job["adoption"])
    acc = {m: _Month() for m in range(adoption - PRE_MONTHS, adoption + POST_MONTHS + 1)}
    for number, pr in prs.items():
        if not job["window_start"] <= pr["createdAt"] < job["window_end"]:
            continue
        login = (pr.get("author") or {}).get("login")
        author = pseudonym(login, rules.key)
        suffix_bot = (login or "").endswith("[bot]")
        agent = (job["repo_key"], number) in rules.agent_prs or rules.listed(pr.get("author"))
        opened = acc.get(month_index(pr["createdAt"]))
        if opened is not None:
            opened.opened_agent += agent
            opened.opened_human += not agent
            opened.opened_human_nobot += not agent and not suffix_bot
        merged = acc.get(month_index(pr["mergedAt"])) if pr.get("mergedAt") else None
        if merged is not None:
            hours = _hours(pr["createdAt"], pr["mergedAt"])
            merged.ttm.append(hours)
            if not suffix_bot:
                merged.ttm_nobot.append(hours)
            merger = pr.get("mergedBy")
            merger_id = pseudonym((merger or {}).get("login"), rules.key)
            if not rules.is_bot(merger) and merger_id != author:
                merged.mergers.add(merger_id)
        for review in pr["reviews"]:
            month = (
                acc.get(month_index(review["submittedAt"])) if review.get("submittedAt") else None
            )
            if month is None or review.get("state") not in COUNTED_STATES:
                continue
            actor = review.get("author")
            reviewer = pseudonym((actor or {}).get("login"), rules.key)
            if rules.is_bot(actor) or reviewer == author:
                continue
            month.reviewers.add(reviewer)
            month.n_reviews += 1
    return acc


def _write_table(path: Path, rows: list[dict[str, Any]], schema: pa.Schema) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), temp)
    temp.replace(path)


def derive(
    root: Path,
    key: bytes,
    agent_prs: Set[tuple[str, int]],
    agent_logins: Set[str],
    logins_sha256: str | None = None,
) -> dict[str, int]:
    """Write derived/panel_v1, derived/eligibility_v1, sealed/post_window and DERIVE_MANIFEST."""
    if len(key) < MIN_KEY_BYTES:
        raise FailClosedError(f"the pull key must hold at least {MIN_KEY_BYTES} bytes")
    if (root / "split").exists():
        raise FailClosedError(
            "split/ exists: moving dev repositories' post-window rows out of sealed/ is week-2"
            " work, so derive refuses"
        )
    rules = _Rules(key, frozenset(agent_prs), frozenset(agent_logins))
    panel: list[dict[str, Any]] = []
    sealed: list[dict[str, Any]] = []
    eligibility: list[dict[str, Any]] = []
    with exclusive(root), closing(_ledger(root)) as db:
        jobs = db.execute(
            "SELECT * FROM jobs WHERE phase = 'prs' AND status = 'done' ORDER BY repo_key"
        ).fetchall()
        not_done = db.execute(
            "SELECT COUNT(*) FROM jobs WHERE phase = 'prs' AND status != 'done'"
        ).fetchone()[0]
        for job in jobs:
            prs = _pull_requests(_verified_pages(root, db, job["repo_key"]))
            adoption = month_index(job["adoption"])
            months = _months(job, prs, rules)
            for month, counts in sorted(months.items()):
                (panel if month < adoption else sealed).append(counts.row(job["repo_key"], month))
            post = range(adoption + 1, adoption + POST_MONTHS + 1)
            opened = sum(months[m].opened_agent for m in post)
            eligibility.append({"repo_key": job["repo_key"], "opened_agent_post": opened})
    _write_table(root / "derived" / "panel_v1.parquet", panel, PANEL_SCHEMA)
    _write_table(root / "derived" / "eligibility_v1.parquet", eligibility, ELIGIBILITY_SCHEMA)
    _write_table(root / "sealed" / "post_window.parquet", sealed, PANEL_SCHEMA)
    _atomic_write(
        root / DERIVE_MANIFEST, json.dumps({"agent_logins_sha256": logins_sha256}).encode()
    )
    return {"repositories": len(jobs), "not_done": not_done, "pre_rows": len(panel)}


def http_transport(token: str) -> Transport:
    """POST to the GraphQL endpoint; transport failures come back as status 0 and are retried."""

    def send(body: bytes) -> Response:
        request = urllib.request.Request(
            ENDPOINT,
            data=body,
            method="POST",
            headers={
                "Authorization": f"bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "bindline-gh-pull",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:  # noqa: S310 - as above
                return Response(reply.status, dict(reply.headers.items()), reply.read())
        except urllib.error.HTTPError as exc:
            return Response(exc.code, dict(exc.headers.items()), exc.read())
        except (urllib.error.URLError, OSError) as exc:
            return Response(0, {}, str(exc).encode())

    return send


SYSTEM_CLOCK = Clock(
    now=lambda: datetime.now(UTC), sleep=time.sleep, jitter=lambda: secrets.randbelow(1000) / 1000
)


def data_root(arg: Path | None) -> Path:
    value = arg or (Path(os.environ["BINDLINE_DATA"]) if os.environ.get("BINDLINE_DATA") else None)
    if value is None:
        raise FailClosedError("set BINDLINE_DATA or pass --data-root")
    return value


def _secret(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise FailClosedError(f"set {name}; it is read from the environment only")
    return value


def _aidev_table(root: Path) -> Path:
    revision = json.loads(AIDEV_MANIFEST.read_text(encoding="utf-8"))["revision"]
    table = root / "aidev" / str(revision) / "all_pull_request.parquet"
    if not table.is_file():
        raise FailClosedError(f"{table} is missing; fetch and verify AIDev first (aidev_pin.py)")
    return table


def _agent_prs(table: Path) -> set[tuple[str, int]]:
    columns = pq.read_table(table, columns=["repo_url", "number"]).to_pydict()
    return {
        (repo_key(u), int(n)) for u, n in zip(columns["repo_url"], columns["number"], strict=True)
    }


def _agent_logins(path: Path) -> tuple[set[str], str | None]:
    if not path.is_file():
        print(f"note: {path.name} is absent, so agent PRs come from AIDev's rows only")
        return set(), None
    blob = path.read_bytes()
    lines = blob.decode("utf-8").splitlines()
    logins = {s.strip() for s in lines if s.strip() and not s.startswith("#")}
    return logins, hashlib.sha256(blob).hexdigest()


def _stop_at(text: str | None) -> datetime | None:
    if text is None:
        return None
    instant = datetime.fromisoformat(text)
    if instant.tzinfo is None:
        raise FailClosedError("--stop-at needs a UTC offset, for example 2026-10-23T06:00:00Z")
    return instant.astimezone(UTC)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gh_pull.py", description=DESCRIPTION)
    parser.add_argument("--data-root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    first = sub.add_parser("init", help="seed jobs from T1's step-0 candidates")
    first.add_argument("--pull-id", required=True)
    first.add_argument("--aidev", type=Path, help="all_pull_request.parquet (default: the pin)")
    pull = sub.add_parser("run", help="pull until done or capped")
    pull.add_argument("--max-hours", type=float)
    pull.add_argument("--max-points", type=int)
    pull.add_argument("--stop-at")
    pull.add_argument("--retry-failed", action="store_true")
    sub.add_parser("status", help="counts, mean page cost and ETA")
    sub.add_parser("verify", help="list pages whose file no longer matches the ledger")
    again = sub.add_parser("reset", help="set repositories' pages aside and pull them again")
    again.add_argument("repo_keys", nargs="+", metavar="REPO_KEY")
    sub.add_parser("derive", help="write derived/ and sealed/ tables")
    args = parser.parse_args(argv)
    try:
        root = data_root(args.data_root)
        if args.command == "init":
            found, counts = candidates(args.aidev or _aidev_table(root))
            print(
                f"step 0: {counts['meet']} meet both conditions, {counts['left_censored']}"
                f" left-censored, {counts['candidates']} candidates"
            )
            print(f"init: {init(root, args.pull_id, found)} jobs seeded")
        elif args.command == "run":
            token = _secret("BINDLINE_GH_TOKEN")
            result = run(
                root,
                http_transport(token),
                SYSTEM_CLOCK,
                max_hours=args.max_hours,
                max_points=args.max_points,
                stop_at=_stop_at(args.stop_at),
                retry_failed=args.retry_failed,
            )
            stopped = f", stopped by {result.stopped}" if result.stopped else ""
            print(f"run: {result.requests} requests, {result.points} points{stopped}")
        elif args.command == "status":
            print(status(root))
        elif args.command == "verify":
            bad = verify(root)
            for repo, page_no, part, reason in bad:
                print(f"{repo} page {page_no} part {part}: {reason}")
            print(f"verify: {len(bad)} pages to reset" if bad else "verify: every page matches")
            return 1 if bad else 0
        elif args.command == "reset":
            moved = reset(root, args.repo_keys, datetime.now(UTC))
            print(
                f"reset: {len(args.repo_keys)} repositories queued again, {moved} pages set aside"
            )
        else:
            key = _secret("BINDLINE_PULL_KEY").encode()
            if len(key) < MIN_KEY_BYTES:
                raise FailClosedError(f"BINDLINE_PULL_KEY must hold at least {MIN_KEY_BYTES} bytes")
            logins, used = _agent_logins(AGENT_LOGINS)
            counts = derive(root, key, _agent_prs(_aidev_table(root)), logins, used)
            print(
                f"derive: {counts['repositories']} repositories, {counts['pre_rows']} pre-window"
                f" rows; {counts['not_done']} in the PR phase not done, left out;"
                f" {AGENT_LOGINS.name} sha256 {used or 'absent'}"
            )
    except FailClosedError as exc:
        print(f"gh_pull: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
