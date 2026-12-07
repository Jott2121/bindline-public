"""Pre-registered tests for card schema v0 (plan §3, PR-09a). IDs C-01..C-07.

Committed before the code they test. The fixture set and the property invariants PS-1..PS-8 are
PR-09b. Every card here is synthetic.
"""

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from bindline.cards import canonical, model, validate

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "examples" / "cards"
Doc = dict[str, Any]


def load(name: str) -> Doc:
    doc: Doc = json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    return doc


def card(doc: Doc) -> model.Card:
    return model.Card.model_validate_json(json.dumps(doc))


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


def test_c01_the_three_examples_are_valid() -> None:
    for name in ("C-0001", "C-0002", "C-0003"):
        result = validate.check_text((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
        assert (result.rule, result.card is not None) == ("OK", True), (name, result.message)


def set_(path: str, value: object) -> Callable[[Doc], None]:
    """A mutation that sets the dotted `path` to `value`, or deletes it when value is DELETE."""

    def apply(doc: Doc) -> None:
        *parents, leaf = path.split(".")
        target = doc
        for key in parents:
            target = target[key]
        if value is DELETE:
            del target[leaf]
        else:
            target[leaf] = value

    return apply


DELETE = object()
ESTIMATE = {"estimate": 0.72, "ci_low": 0.63, "ci_high": 0.80, "n": 100, "ci_method": "wilson"}

# (rule, base example, mutation): each mutation breaks exactly one rule.
BAD: dict[str, tuple[str, str, Callable[[Doc], None]]] = {
    "unknown-top": ("V-01", "C-0001", set_("colour", "red")),
    "unknown-nested": ("V-01", "C-0001", set_("performer.extra", 1)),
    "schema-version": ("V-02", "C-0001", set_("schema_version", "card/v1")),
    "card-id": ("V-02", "C-0001", set_("card_id", "C-1")),
    "owner-person": ("V-03", "C-0001", set_("owner_role", "Jane Doe")),
    "task-free-text": ("V-03", "C-0001", set_("task_class", "code.review")),
    "hash-short": ("V-04", "C-0001", set_("provenance.receipt_hash", "sha256:abc")),
    "commit-branch": ("V-04", "C-0001", set_("provenance.harness_commit", "main")),
    "pin-main": ("V-04", "C-0002", set_("provenance.dataset_pin", "hf:example/synthetic@main")),
    "naive": ("V-05", "C-0001", set_("measured_at", "2026-10-20T00:00:00")),
    "micro": ("V-05b", "C-0001", set_("measured_at", "2026-10-20T00:00:00.500000Z")),
    "no-life": ("V-06", "C-0001", set_("expires_at", "2026-10-20T00:00:00Z")),
    "lab-91d": ("V-07", "C-0001", set_("expires_at", "2027-01-19T00:00:00Z")),
    "lab-no-protocol": ("V-08", "C-0001", set_("provenance.sampling_protocol_hash", DELETE)),
    "prior-no-source": ("V-08", "C-0003", set_("provenance.source_ref", DELETE)),
    "fieldoss-levels": ("V-09", "C-0002", set_("metrics.success_at_80", ESTIMATE)),
    "lab-no-success": ("V-10", "C-0001", set_("metrics.success_at_80", DELETE)),
    "lab-small-n": ("V-10", "C-0001", set_("metrics.success_at_80.n", 29)),
    "ci-order": ("V-10", "C-0001", set_("metrics.success_at_80.ci_low", 0.75)),
    "p90-below-median": ("V-10", "C-0001", set_("metrics.verify_minutes_p90", 3.0)),
    "known-null": ("V-11", "C-0001", set_("performer.version", None)),
    "unknown-named": ("V-11", "C-0003", set_("performer.version", "v2")),
    "hosted-bare": ("V-11b", "C-0001", set_("performer.kind", "hosted")),
    "pin-mismatch": ("V-11b", "C-0002", set_("performer.version", "6" * 40)),
    "fieldoss-local": ("V-11b", "C-0002", set_("performer.kind", "local")),
    "self-supersede": ("V-13", "C-0001", set_("supersedes", "C-0001")),
    "string-number": ("V-00", "C-0001", set_("metrics.success_at_80.estimate", "0.72")),
    "no-title": ("V-00", "C-0001", set_("title", DELETE)),
}


@pytest.mark.parametrize(("rule", "base", "mutate"), BAD.values(), ids=list(BAD))
def test_c02_each_rule_rejects_with_its_id(
    rule: str, base: str, mutate: Callable[[Doc], None]
) -> None:
    doc = load(base)
    mutate(doc)
    result = validate.check_text(json.dumps(doc))
    assert result.card is None
    assert result.rule == rule, result.message


def field_card(*, protocol: bool) -> Doc:
    doc = load("C-0001")
    doc["grade"] = "FIELD"
    doc["provenance"] = {"receipt_hash": "sha256:" + "a" * 64, "org_scope": "BU-OPS/recon.faulted"}
    if protocol:
        doc["provenance"]["sampling_protocol_hash"] = "sha256:" + "b" * 64
    return doc


def test_c03_v12_field_card_needs_a_protocol_hash_when_its_class_does() -> None:
    assert validate.check_text(json.dumps(field_card(protocol=False))).rule == "V-12"
    assert validate.check_text(json.dumps(field_card(protocol=True))).rule == "OK"
    triage = field_card(protocol=False)
    triage["task_class"] = "ticket.triage"
    assert validate.check_text(json.dumps(triage)).rule == "OK"


GOOD: dict[str, list[Callable[[Doc], None]]] = {
    # Valid: version status is not LAB provenance (plan §3.3); the effective grade is PRIOR.
    "lab-version-unknown": [
        set_("performer.version", None),
        set_("performer.version_status", "unknown"),
    ],
    "hosted-known": [
        set_("performer.kind", "hosted"),
        set_("performer.version", "lab-model-a@1.4.2@2026-10-01"),
    ],
    "offset": [set_("measured_at", "2026-10-20T02:00:00+02:00")],
}


@pytest.mark.parametrize("mutations", GOOD.values(), ids=list(GOOD))
def test_c04_valid_variants_pass(mutations: list[Callable[[Doc], None]]) -> None:
    doc = load("C-0001")
    for mutate in mutations:
        mutate(doc)
    result = validate.check_text(json.dumps(doc))
    assert result.rule == "OK", result.message


def test_c05_status_is_half_open_and_events_only_shorten() -> None:
    c1 = card(load("C-0001"))
    start, end = at("2026-10-20T00:00:00Z"), at("2027-01-18T00:00:00Z")
    one = timedelta(seconds=1)
    assert model.status(c1, start - one) == "NOT_YET_VALID"
    assert model.status(c1, start) == "ACTIVE"
    assert model.status(c1, end - one) == "ACTIVE"
    assert model.status(c1, end) == "EXPIRED"
    assert model.status(c1, end + timedelta(days=400)) == "EXPIRED"
    fired: dict[model.Event, datetime] = {"performer_version_change": start + timedelta(days=10)}
    assert model.effective_expiry(c1, fired) == start + timedelta(days=10)
    assert model.status(c1, start + timedelta(days=9), fired) == "ACTIVE"
    assert model.status(c1, start + timedelta(days=10), fired) == "EXPIRED"
    unlisted: dict[model.Event, datetime] = {"dataset_superseded": start + timedelta(days=10)}
    assert model.effective_expiry(c1, unlisted) == end
    before: dict[model.Event, datetime] = {"performer_version_change": start - timedelta(days=1)}
    assert model.effective_expiry(c1, before) == end
    with pytest.raises(ValueError, match="aware"):
        model.status(c1, datetime(2026, 10, 25))  # noqa: DTZ001 - the naive instant is the test


def test_c06_version_unknown_caps_the_effective_grade_at_prior() -> None:
    assert model.effective_grade(card(load("C-0003"))) == "PRIOR"
    assert model.effective_grade(card(load("C-0001"))) == "LAB"
    doc = load("C-0001")
    doc["performer"].update(version=None, version_status="unknown")
    assert model.effective_grade(card(doc)) == "PRIOR"


def test_c07_content_hash_is_canonical() -> None:
    doc = load("C-0001")
    c1 = card(doc)
    shuffled = json.dumps(dict(reversed(list(doc.items()))), indent=3)
    offset = dict(doc, measured_at="2026-10-20T02:00:00+02:00")
    assert canonical.content_hash(model.Card.model_validate_json(shuffled)) == (
        canonical.content_hash(c1)
    )
    assert canonical.content_hash(card(offset)) == canonical.content_hash(c1)
    body = json.dumps(
        c1.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    assert '"measured_at":"2026-10-20T00:00:00Z"' in body
    expected = "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
    assert canonical.content_hash(c1) == expected
    assert canonical.canonical_json(c1) == body.encode("utf-8")
    assert c1.measured_at.tzinfo == UTC
