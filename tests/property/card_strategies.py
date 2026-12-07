"""Hypothesis strategies that build valid cards directly, never by filtering (plan §3.8).

Closed fields come from the model's own vocabularies; `measured_at` is a whole-second UTC instant;
`expires_at` lies 1 to the grade's maximum horizon in days later; provenance, performer and metrics
are generated from the grade, so every rule V-01 to V-13 holds by construction. A card that is not
synthetic gets hashes that start with ten distinct digits, so V-17 holds by construction too.
"""

import json
from datetime import UTC, date, datetime, timedelta
from typing import Any, get_args

from hypothesis import strategies as st

from bindline.cards import model

Doc = dict[str, Any]
HEX = "0123456789abcdef"
SAFE = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,-"
EVENTS: tuple[model.Event, ...] = (
    "performer_version_change",
    "dataset_superseded",
    "protocol_change",
)
SHAPES = ("relative_review_rounds", "relative_acceptance", "latency_scaling")


def hexes(n: int) -> st.SearchStrategy[str]:
    return st.text(alphabet=HEX, min_size=n, max_size=n)


sha256 = hexes(64).map(lambda h: "sha256:" + h)
commits = hexes(40)
# Ten distinct leading digits: more than 4 distinct, no block of 8 or fewer repeats, not the empty
# input's SHA-256 (V-17), whatever follows.
measured_sha256 = hexes(54).map(lambda h: "sha256:0123456789" + h)
measured_commits = hexes(30).map(lambda h: "0123456789" + h)
texts = st.text(alphabet=SAFE, max_size=60)
instants = st.datetimes(min_value=datetime(2020, 1, 1), max_value=datetime(2030, 12, 31)).map(  # noqa: DTZ001 - naive bounds; UTC is attached below
    lambda d: d.replace(microsecond=0, tzinfo=UTC)
)
card_ids = st.integers(0, 9999).map(lambda n: f"C-{n:04d}")


def iso(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@st.composite
def estimates(draw: st.DrawFn, min_n: int = 1) -> Doc:
    low, mid, high = sorted(draw(st.floats(0, 1, allow_nan=False)) for _ in range(3))
    return {
        "estimate": mid,
        "ci_low": low,
        "ci_high": high,
        "n": draw(st.integers(min_n, 10_000)),
        "ci_method": draw(st.sampled_from(["wilson", "bootstrap-percentile"])),
    }


@st.composite
def performers(draw: st.DrawFn, grade: model.Grade, pin_revision: str) -> Doc:
    kind = "population" if grade == "FIELD-OSS" else draw(st.sampled_from(["hosted", "local"]))
    known = draw(st.booleans())
    version: str | None = None
    if known and kind == "population":
        version = pin_revision
    elif known and kind == "hosted":
        model_id = draw(st.from_regex(r"[A-Za-z0-9._:/-]{1,20}", fullmatch=True))
        client = draw(st.from_regex(r"[A-Za-z0-9._+-]{1,10}", fullmatch=True))
        pinned = draw(st.dates(date(2020, 1, 1), date(2030, 12, 31)))
        version = f"{model_id}@{client}@{pinned.isoformat()}"
    elif known:
        version = draw(st.text(alphabet=SAFE, min_size=1, max_size=40))
    return {
        "model_family": draw(st.from_regex(r"[a-z0-9][a-z0-9.-]{1,20}", fullmatch=True)),
        "model": draw(st.from_regex(r"[A-Za-z0-9._:/-]{1,40}", fullmatch=True)),
        "kind": kind,
        "version": version,
        "version_status": "known" if known else "unknown",
    }


@st.composite
def metrics(draw: st.DrawFn, grade: model.Grade) -> Doc:
    if grade == "FIELD-OSS":
        keys = draw(st.sets(st.sampled_from(SHAPES)))
        values = {k: draw(st.floats(0, 10, allow_nan=False)) for k in sorted(keys)}
        return {"shape": values} if values else {}
    out: Doc = {}
    if grade == "LAB" or draw(st.booleans()):
        out["success_at_80"] = draw(estimates(min_n=model.LAB_MIN_N if grade == "LAB" else 1))
    if draw(st.booleans()):
        median, p90 = sorted(draw(st.floats(0, 600, allow_nan=False)) for _ in range(2))
        out["verify_minutes_median"], out["verify_minutes_p90"] = median, p90
    return out


@st.composite
def card_docs(draw: st.DrawFn) -> Doc:
    """A valid card as a JSON-ready dict."""
    grade: model.Grade = draw(st.sampled_from(model.GRADE_ORDER))
    task: model.TaskClass = draw(st.sampled_from(sorted(model.REQUIRES_SAMPLING_PROTOCOL)))
    measured = draw(instants)
    expires = measured + timedelta(days=draw(st.integers(1, model.MAX_HORIZON_DAYS[grade])))
    pin_revision = draw(commits)
    required = model.REQUIRED_PROVENANCE[grade]
    synthetic = draw(st.booleans())
    hashes, harness = (sha256, commits) if synthetic else (measured_sha256, measured_commits)
    provenance: Doc = {}
    if "receipt_hash" in required:
        provenance["receipt_hash"] = draw(hashes)
    if "harness_commit" in required:
        provenance["harness_commit"] = draw(harness)
    if "dataset_pin" in required:
        provenance["dataset_pin"] = f"hf:example/synthetic@{pin_revision}"
    if "org_scope" in required:
        provenance["org_scope"] = draw(st.text(alphabet=SAFE, min_size=1, max_size=120))
    if "source_ref" in required:
        provenance["source_ref"] = draw(st.text(alphabet=SAFE, min_size=1, max_size=300))
    if "sampling_protocol_hash" in required or (
        grade != "PRIOR" and model.REQUIRES_SAMPLING_PROTOCOL[task]
    ):
        provenance["sampling_protocol_hash"] = draw(hashes)
    card_id = draw(card_ids)
    step = draw(st.none() | st.integers(1, 9999))  # a different id by construction, not filtering
    supersedes = None if step is None else f"C-{(int(card_id[2:]) + step) % 10000:04d}"
    doc: Doc = {
        "schema_version": "card/v0",
        "card_id": card_id,
        "title": draw(st.text(alphabet=SAFE, min_size=3, max_size=120)),
        "task_class": task,
        "owner_role": draw(st.sampled_from(sorted(get_args(model.OwnerRole)))),
        "grade": grade,
        "performer": draw(performers(grade, pin_revision)),
        "measured_at": iso(measured),
        "expires_at": iso(expires),
        "expiry_events": sorted(draw(st.sets(st.sampled_from(EVENTS)))),
        "provenance": provenance,
        "metrics": draw(metrics(grade)),
        "is_synthetic": synthetic,
        "notes": draw(st.text(alphabet=SAFE, max_size=500)),
    }
    if supersedes is not None:
        doc["supersedes"] = supersedes
    return doc


def card(doc: Doc) -> model.Card:
    return model.Card.model_validate_json(json.dumps(doc))
