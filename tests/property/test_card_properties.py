"""Property invariants PS-1..PS-8 for card schema v0 (plan §3.8, PR-09b).

Run with `HYPOTHESIS_PROFILE=ci` in CI (200 examples, derandomized). Cards come from
`card_strategies.card_docs`, which builds valid cards directly.
"""

import copy
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from card_strategies import EVENTS, Doc, card, card_docs, instants
from hypothesis import given
from hypothesis import strategies as st

from bindline.cards import canonical, model, validate

REPO = Path(__file__).resolve().parents[2]
SCHEMA = jsonschema.Draft202012Validator(
    json.loads((REPO / "schemas" / "card.v0.schema.json").read_text(encoding="utf-8"))
)


@given(card_docs(), st.data())
def test_ps1_round_trip_and_hash_ignore_key_order_and_whitespace(
    doc: Doc, data: st.DataObject
) -> None:
    c = card(doc)
    assert model.Card.model_validate_json(c.model_dump_json()) == c
    order = data.draw(st.permutations(list(doc)))
    indent = data.draw(st.none() | st.integers(0, 4))
    again = model.Card.model_validate_json(json.dumps({k: doc[k] for k in order}, indent=indent))
    assert canonical.content_hash(again) == canonical.content_hash(c)


def _set(doc: Doc, path: str, value: object) -> Doc:
    out = copy.deepcopy(doc)
    *parents, leaf = path.split(".")
    target = out
    for key in parents:
        target = target[key]
    target[leaf] = value
    return out


def _delete(doc: Doc, path: str) -> Doc:
    out = copy.deepcopy(doc)
    *parents, leaf = path.split(".")
    target = out
    for key in parents:
        target = target[key]
    del target[leaf]
    return out


# Single-field mutations inside the exportable subset: each breaks a type, enum, pattern, length,
# required or additionalProperties constraint that the JSON Schema states too.
EXPORTABLE: dict[str, Any] = {
    "unknown-top": lambda d: _set(d, "zz_extra", 1),
    "unknown-performer": lambda d: _set(d, "performer.zz_extra", 1),
    "unknown-provenance": lambda d: _set(d, "provenance.zz_extra", 1),
    "schema-version": lambda d: _set(d, "schema_version", "card/v9"),
    "card-id": lambda d: _set(d, "card_id", "C-12"),
    "owner": lambda d: _set(d, "owner_role", "not-a-member"),
    "task": lambda d: _set(d, "task_class", "not-a-member"),
    "grade": lambda d: _set(d, "grade", "GOLD"),
    "kind": lambda d: _set(d, "performer.kind", "remote"),
    "receipt-pattern": lambda d: _set(d, "provenance.receipt_hash", "sha256:zz"),
    "title-short": lambda d: _set(d, "title", "ab"),
    "flag-type": lambda d: _set(d, "is_synthetic", "yes"),
    "no-title": lambda d: _delete(d, "title"),
    "no-performer-kind": lambda d: _delete(d, "performer.kind"),
}


def _pydantic_ok(doc: Doc) -> bool:
    return validate.check_text(json.dumps(doc)).card is not None


@given(card_docs(), st.sampled_from(sorted(EXPORTABLE)))
def test_ps2_pydantic_and_jsonschema_agree_on_the_exportable_subset(doc: Doc, name: str) -> None:
    assert _pydantic_ok(doc)
    assert SCHEMA.is_valid(doc)
    mutated = EXPORTABLE[name](doc)
    assert not _pydantic_ok(mutated), name
    assert not SCHEMA.is_valid(mutated), name


REQUIRED = [
    "schema_version",
    "card_id",
    "title",
    "task_class",
    "owner_role",
    "grade",
    "performer",
    "measured_at",
    "expires_at",
    "provenance",
    "is_synthetic",
    "performer.model_family",
    "performer.model",
    "performer.kind",
    "performer.version",
    "performer.version_status",
]
CLOSED = [
    "schema_version",
    "task_class",
    "owner_role",
    "grade",
    "performer.kind",
    "performer.version_status",
]
OBJECTS = ["", "performer", "provenance", "metrics"]


@given(card_docs(), st.data())
def test_ps3_fail_closed(doc: Doc, data: st.DataObject) -> None:
    deleted = _delete(doc, data.draw(st.sampled_from(REQUIRED)))
    assert not _pydantic_ok(deleted)
    where = data.draw(st.sampled_from(OBJECTS))
    extra = _set(doc, f"{where}.zz_extra" if where else "zz_extra", data.draw(st.integers()))
    assert not _pydantic_ok(extra)
    outside = data.draw(st.text(min_size=1, max_size=20))
    field = data.draw(st.sampled_from(CLOSED))
    if outside not in {"card/v0", "known", "unknown", "hosted", "local", "population"} | set(
        model.GRADE_ORDER
    ) | set(model.REQUIRES_SAMPLING_PROTOCOL) | set(model.MAX_HORIZON_DAYS):
        assert not _pydantic_ok(_set(doc, field, outside))


def _fired(data: st.DataObject, c: model.Card) -> dict[model.Event, datetime]:
    events = data.draw(st.sets(st.sampled_from(EVENTS)))
    span = (c.expires_at - c.measured_at) * 2
    return {
        e: c.measured_at + data.draw(st.timedeltas(timedelta(days=-30), span))
        for e in sorted(events)
    }


@given(card_docs(), st.data())
def test_ps4_status_is_monotone_in_time_and_expired_is_absorbing(
    doc: Doc, data: st.DataObject
) -> None:
    c = card(doc)
    fired = _fired(data, c)
    horizon = (c.expires_at - c.measured_at) * 3
    t1 = c.measured_at + data.draw(st.timedeltas(timedelta(0), horizon))
    t2 = t1 + data.draw(st.timedeltas(timedelta(0), horizon))
    if model.status(c, t2, fired) == "ACTIVE":
        assert model.status(c, t1, fired) == "ACTIVE"
    if model.status(c, t1, fired) == "EXPIRED":
        assert model.status(c, t2, fired) == "EXPIRED"


@given(card_docs(), st.data())
def test_ps5_events_only_shorten(doc: Doc, data: st.DataObject) -> None:
    c = card(doc)
    fired = _fired(data, c)
    unused = [e for e in EVENTS if e not in fired]
    if unused:
        extra = data.draw(st.sampled_from(unused))
        when = c.measured_at + data.draw(st.timedeltas(timedelta(days=-30), timedelta(days=400)))
        more = {**fired, extra: when}
        assert model.effective_expiry(c, more) <= model.effective_expiry(c, fired)
        if extra not in c.expiry_events:
            assert model.effective_expiry(c, more) == model.effective_expiry(c, fired)
    assert model.effective_expiry(c, fired) <= c.expires_at


@given(card_docs())
def test_ps6_version_unknown_caps_at_prior_and_never_raises_the_grade(doc: Doc) -> None:
    c = card(doc)
    effective = model.effective_grade(c)
    if c.performer.version_status == "unknown":
        assert effective == "PRIOR"
    assert model.GRADE_ORDER.index(effective) <= model.GRADE_ORDER.index(c.grade)


@given(card_docs(), st.integers(-12 * 60, 14 * 60), instants)
def test_ps7_offsets_do_not_change_status_or_hash_and_naive_is_rejected(
    doc: Doc, minutes: int, as_of: datetime
) -> None:
    c = card(doc)
    zone = timezone(timedelta(minutes=minutes))
    shifted = dict(
        doc,
        measured_at=c.measured_at.astimezone(zone).isoformat(),
        expires_at=c.expires_at.astimezone(zone).isoformat(),
    )
    c2 = card(shifted)
    assert canonical.content_hash(c2) == canonical.content_hash(c)
    assert model.status(c2, as_of.astimezone(zone)) == model.status(c, as_of)
    naive = dict(doc, measured_at=doc["measured_at"].removesuffix("Z"))
    assert validate.check_text(json.dumps(naive)).rule == "V-05"


class _NoNow(datetime):
    @classmethod
    def now(cls, tz: object = None) -> "_NoNow":
        del tz
        raise AssertionError("hidden clock: datetime.now")

    @classmethod
    def utcnow(cls) -> "_NoNow":
        raise AssertionError("hidden clock: datetime.utcnow")


class _NoToday(date):
    @classmethod
    def today(cls) -> "_NoToday":
        raise AssertionError("hidden clock: date.today")


@given(card_docs(), instants)
def test_ps8_no_hidden_clock(doc: Doc, as_of: datetime) -> None:
    with pytest.raises(TypeError):
        model.status(card(doc))  # type: ignore[call-arg]  # as_of is required
    with pytest.MonkeyPatch.context() as mp:
        for module in (model, validate):
            mp.setattr(module, "datetime", _NoNow)
        mp.setattr(model, "date", _NoToday)
        result = validate.check_text(json.dumps(doc))
        assert result.card is not None
        model.status(result.card, as_of)
