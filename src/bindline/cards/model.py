"""Agent Capacity Card schema v0 (plan §3): the model, its rules, and a card's status at an instant.

Every rule failure is a rejection whose message starts with its rule id (plan §3.7). Field-level
rules come from the types. The cross-field rules (V-05b to V-17) are validators; they do not export
to JSON Schema. The Literals below repeat `vocab/*.yaml`, and `tests/unit/test_vocab_sync.py`
checks that the two match. No function here reads the clock: every status takes `as_of`.
"""

import hashlib
import re
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal, Self, get_args

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)

Sha256 = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
Commit = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
CardId = Annotated[str, StringConstraints(pattern=r"^C-\d{4}$")]
DatasetPin = Annotated[str, StringConstraints(pattern=r"^hf:[\w.-]+/[\w.-]+@[0-9a-f]{40}$")]
Grade = Literal["PRIOR", "FIELD-OSS", "LAB", "FIELD"]
OwnerRole = Literal[
    "FPA", "HR-WFP", "BU-OPS", "PLATFORM", "FINOPS", "LEGAL", "IAUDIT", "LAB-HARNESS"
]
TaskClass = Literal[
    "recon.faulted", "testgen.mutant", "oss.pr-review", "ticket.triage", "doc.drafting"
]
FROZEN_CLASSES: tuple[str, ...] = get_args(TaskClass)
# A deployment's own task class (A-0006 Change 7): dotted lowercase words, like the frozen five.
CLASS_NAME = r"^[a-z][a-z0-9-]{0,39}(\.[a-z][a-z0-9-]{0,39}){1,3}$"
DeploymentClass = Annotated[str, StringConstraints(pattern=CLASS_NAME)]
DECLARED = "task_classes"  # the validation-context key: declared class -> needs a protocol
FROZEN_OWNERS: tuple[str, ...] = get_args(OwnerRole)
OWNER_NAME = r"^[A-Z][A-Z0-9-]{1,19}$"  # a role or org-unit code, like the frozen eight
DeploymentOwner = Annotated[str, StringConstraints(pattern=OWNER_NAME)]
OWNERS = "owner_roles"  # the validation-context key: the deployment's declared owner roles
Event = Literal["performer_version_change", "dataset_superseded", "protocol_change"]
PerformerKind = Literal["hosted", "local", "population"]
Status = Literal["NOT_YET_VALID", "ACTIVE", "EXPIRED"]

GRADE_ORDER: tuple[Grade, ...] = ("PRIOR", "FIELD-OSS", "LAB", "FIELD")
MAX_HORIZON_DAYS: dict[Grade, int] = {"PRIOR": 365, "FIELD-OSS": 365, "LAB": 90, "FIELD": 180}
REQUIRES_SAMPLING_PROTOCOL: dict[str, bool] = {  # the frozen five
    "recon.faulted": True,
    "testgen.mutant": True,
    "oss.pr-review": True,
    "ticket.triage": False,
    "doc.drafting": False,
}
REQUIRED_PROVENANCE: dict[Grade, tuple[str, ...]] = {
    "FIELD": ("receipt_hash", "org_scope"),
    "LAB": ("receipt_hash", "sampling_protocol_hash", "harness_commit"),
    "FIELD-OSS": ("receipt_hash", "sampling_protocol_hash", "dataset_pin"),
    "PRIOR": ("source_ref",),
}
LAB_MIN_N = 30  # V-10 (PROPOSAL)
HOSTED_VERSION = re.compile(r"^[A-Za-z0-9._:/-]{1,80}@[A-Za-z0-9._+-]{1,40}@(\d{4}-\d{2}-\d{2})$")
HASHED = ("receipt_hash", "sampling_protocol_hash", "harness_commit")  # V-17
EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()
EMPTY_SHA1 = "da39a3ee5e6b4b0d3255bfef95601890afd80709"  # V-17, with git's empty tree below
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
FEW_DIGITS, LONGEST_BLOCK = 4, 16  # V-17: a placeholder's distinct digits, its repeated block


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)


class Estimate(Strict):
    """A rate in [0, 1] with its interval."""

    estimate: float = Field(ge=0, le=1)
    ci_low: float = Field(ge=0, le=1)
    ci_high: float = Field(ge=0, le=1)
    n: int = Field(ge=1)
    ci_method: Literal["wilson", "bootstrap-percentile"]

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.ci_low <= self.estimate <= self.ci_high:
            raise ValueError("V-10: ci_low <= estimate <= ci_high must hold")
        return self


class Performer(Strict):
    model_family: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]{1,40}$")
    model: str = Field(pattern=r"^[A-Za-z0-9._:/-]{1,80}$")  # no "@": no revision hides here
    kind: PerformerKind
    version: str | None
    version_status: Literal["known", "unknown"]

    @model_validator(mode="after")
    def _v11(self) -> Self:
        if (self.version is None) != (self.version_status == "unknown"):
            raise ValueError('V-11: version is null exactly when version_status is "unknown"')
        return self


class Provenance(Strict):
    receipt_hash: Sha256 | None = None
    sampling_protocol_hash: Sha256 | None = None
    harness_commit: Commit | None = None
    dataset_pin: DatasetPin | None = None
    org_scope: str | None = Field(default=None, max_length=120)
    source_ref: str | None = Field(default=None, max_length=300)


class Metrics(Strict):
    success_at_80: Estimate | None = None
    success_at_95: Estimate | None = None
    verify_minutes_median: float | None = Field(default=None, ge=0)
    verify_minutes_p90: float | None = Field(default=None, ge=0)
    rework_rate: Estimate | None = None
    rho: float | None = Field(default=None, ge=-1, le=1)
    n_eff: float | None = Field(default=None, gt=0)
    shape: (
        dict[Literal["relative_review_rounds", "relative_acceptance", "latency_scaling"], float]
        | None
    ) = None

    @model_validator(mode="after")
    def _p90_not_below_median(self) -> Self:
        median, p90 = self.verify_minutes_median, self.verify_minutes_p90
        if median is not None and p90 is not None and p90 < median:
            raise ValueError("V-10: verify_minutes_p90 must be at least verify_minutes_median")
        return self


class Signature(Strict):
    """Who vouches for a card (`docs/gate/kit-and-audit.md`, B1): the organization's own staff
    identifier, an owner role, and when. An attestation the organization stands behind; bindline
    records it, it does not authenticate the signer."""

    signer: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._@+-]{0,79}$")
    role: OwnerRole | DeploymentOwner
    signed_at: AwareDatetime

    @field_validator("signed_at")
    @classmethod
    def _utc_whole_seconds(cls, value: datetime) -> datetime:
        if value.microsecond:
            raise ValueError("V-05b: instants must have zero microseconds")
        return value.astimezone(UTC)


class Card(Strict):
    """An Agent Capacity Card, schema v0."""

    schema_version: Literal["card/v0"]
    card_id: CardId
    title: str = Field(min_length=3, max_length=120)
    task_class: TaskClass | DeploymentClass
    owner_role: OwnerRole | DeploymentOwner
    grade: Grade
    performer: Performer
    measured_at: AwareDatetime
    expires_at: AwareDatetime
    expiry_events: tuple[Event, ...] = ()
    provenance: Provenance
    metrics: Metrics = Metrics()
    supersedes: CardId | None = None
    is_synthetic: bool
    notes: str = Field(default="", max_length=500)
    signed_by: Signature | None = None

    @field_validator("measured_at", "expires_at")
    @classmethod
    def _utc_whole_seconds(cls, value: datetime) -> datetime:
        if value.microsecond:
            raise ValueError("V-05b: instants must have zero microseconds")
        return value.astimezone(UTC)

    @field_validator("task_class")
    @classmethod
    def _known_class(cls, value: str, info: ValidationInfo) -> str:
        if value in FROZEN_CLASSES or value in declared(info):
            return value
        raise ValueError(f"V-03: task class {value!r} is not in vocab/task_class.yaml and is not "
                         "declared in the rules folder's task_classes.toml")  # fmt: skip

    @field_validator("owner_role")
    @classmethod
    def _known_owner(cls, value: str, info: ValidationInfo) -> str:
        if value in FROZEN_OWNERS or value in _context(info, OWNERS):
            return value
        raise ValueError(f"V-03: owner role {value!r} is not in vocab/owner_role.yaml and is not "
                         "declared in the rules folder's task_classes.toml")  # fmt: skip

    @model_validator(mode="after")
    def _cross_field_rules(self, info: ValidationInfo) -> Self:
        protocol = {**declared(info), **REQUIRES_SAMPLING_PROTOCOL}  # a frozen class keeps its rule
        needs = protocol[self.task_class]
        owners = _context(info, OWNERS)
        for rule in (_v15, _v06_v07, _v08, _v09, _v10, _v11b, lambda c: _v12(c, needs=needs), _v13,
                     lambda c: _v16(c, owners), _v17):  # fmt: skip
            problem = rule(self)
            if problem:
                raise ValueError(problem)
        return self


def declared(info: ValidationInfo) -> Mapping[str, bool]:
    """The deployment classes the validation context declares, each with whether it needs a
    sampling protocol (A-0006 Change 7). None without a context: only the frozen five validate."""
    found = _context(info, DECLARED)
    return found if isinstance(found, Mapping) else {}


def _context(info: ValidationInfo, key: str) -> Mapping[str, bool] | frozenset[str]:
    found = info.context.get(key) if isinstance(info.context, Mapping) else None
    return found if isinstance(found, (Mapping, frozenset)) else frozenset()


def _v15(card: Card) -> str:
    if card.grade == "FIELD-OSS" and card.task_class not in FROZEN_CLASSES:
        return "V-15: a card of a deployment task class cannot be FIELD-OSS (A-0006 Change 7)"
    return ""


def _v06_v07(card: Card) -> str:
    life = card.expires_at - card.measured_at
    if life <= timedelta(0):
        return "V-06: expires_at must be after measured_at"
    limit = MAX_HORIZON_DAYS[card.grade]
    if life > timedelta(days=limit):
        return f"V-07: a {card.grade} card may live at most {limit} days"
    return ""


def _v08(card: Card) -> str:
    missing = [f for f in REQUIRED_PROVENANCE[card.grade] if getattr(card.provenance, f) is None]
    return f"V-08: {card.grade} needs provenance {', '.join(missing)}" if missing else ""


def _v09(card: Card) -> str:
    if card.grade != "FIELD-OSS":
        return ""
    others = sorted(k for k, v in card.metrics if v is not None and k != "shape")
    return f"V-09: FIELD-OSS carries shape metrics only, not {', '.join(others)}" if others else ""


def _v10(card: Card) -> str:
    if card.grade != "LAB":
        return ""
    success = card.metrics.success_at_80
    if success is None or success.n < LAB_MIN_N:
        return f"V-10: LAB needs success_at_80 with n >= {LAB_MIN_N}"
    return ""


def _v11b(card: Card) -> str:
    performer = card.performer
    if card.grade == "FIELD-OSS" and performer.kind != "population":
        return "V-11b: a FIELD-OSS card's performer is the dataset's agent population"
    if performer.version is None:
        return ""
    if performer.kind == "hosted":
        match = HOSTED_VERSION.fullmatch(performer.version)
        if not match or not _is_date(match[1]):
            return "V-11b: a known hosted version is <model-id>@<client-version>@<YYYY-MM-DD>"
    if performer.kind == "population":
        pin = card.provenance.dataset_pin
        if pin is None or performer.version != pin.rpartition("@")[2]:
            return "V-11b: a population's version is its dataset pin's 40-hex revision"
    return ""


def _v12(card: Card, *, needs: bool) -> str:
    if needs and card.grade != "PRIOR" and card.provenance.sampling_protocol_hash is None:
        return f"V-12: task class {card.task_class} needs sampling_protocol_hash"
    return ""


def _is_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _v16(card: Card, owners: Mapping[str, bool] | frozenset[str]) -> str:
    sig = card.signed_by
    if sig is None:
        return ""
    if sig.signed_at < card.measured_at:
        return "V-16: signed_by.signed_at must not be before measured_at"
    if sig.role not in FROZEN_OWNERS and sig.role not in owners:
        return f"V-16: signed_by.role {sig.role!r} is not a known owner role"
    return ""


def is_placeholder(digits: str) -> bool:
    """V-17: at most 4 distinct hex digits, a block of 1 to 16 repeated to the full length, the
    SHA-256 or SHA-1 of empty input, or git's empty tree. A made-up hash that looks random is not
    caught."""
    if len(set(digits)) <= FEW_DIGITS or digits in (EMPTY_SHA256, EMPTY_SHA1, EMPTY_TREE):
        return True
    return any((digits[:k] * len(digits))[: len(digits)] == digits
               for k in range(1, LONGEST_BLOCK + 1))  # fmt: skip


def _v17(card: Card) -> str:
    if card.is_synthetic:  # a synthetic card says what it is, so it keeps its placeholders
        return ""
    for name in HASHED:
        value = getattr(card.provenance, name)
        if value is not None and is_placeholder(value.removeprefix("sha256:")):
            return f"V-17: provenance.{name} is a placeholder; only a synthetic card may carry one"
    return ""


def _v13(card: Card) -> str:
    return "V-13: a card cannot supersede itself" if card.supersedes == card.card_id else ""


def effective_grade(card: Card) -> Grade:
    """PRIOR if the performer's version is unknown (ADR-0009), else the declared grade."""
    return "PRIOR" if card.performer.version_status == "unknown" else card.grade


def _aware(instant: datetime, name: str) -> datetime:
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return instant.astimezone(UTC)


def effective_expiry(card: Card, fired: Mapping[Event, datetime] | None = None) -> datetime:
    """The earlier of expires_at and the first listed event that fired at or after measured_at.

    An event the card does not list never shortens it. An event before measured_at is already
    reflected in the measurement, so it does not shorten the card either.
    """
    ends = [card.expires_at]
    for event, when in (fired or {}).items():
        instant = _aware(when, f"the {event} instant")
        if event in card.expiry_events and instant >= card.measured_at:
            ends.append(instant)
    return min(ends)


def status(card: Card, as_of: datetime, fired: Mapping[Event, datetime] | None = None) -> Status:
    """NOT_YET_VALID before measured_at; ACTIVE on [measured_at, effective expiry); else EXPIRED."""
    instant = _aware(as_of, "as_of")
    if instant < card.measured_at:
        return "NOT_YET_VALID"
    return "ACTIVE" if instant < effective_expiry(card, fired) else "EXPIRED"
