"""Overrides with a named approver (`docs/gate/kit-and-audit.md`, B2).

`rules/overrides.toml` is a list of `[[override]]` entries. Each names a BLOCK rule and one claim,
by the claim row's own cell and quarter (never its `saved_in` cell); a `max_claimed_saving` past
which it lapses; an approver (a staff identifier) and an approver role, which must differ from the
claim's owner; a reason of at least 20 characters; and `approved_at` and `expires_at`, at most 92
days apart. An override is live when `approved_at <= as_of < expires_at`.

A live override that matches a BLOCK finding takes it out of the blocks: the finding goes to
`overridden_claims.csv` and the report's own section, the claim's disposition becomes
"overridden", and the run exits 10 at best. A FLAG cannot be overridden, and neither can G-03 or
G-05, which are arithmetic: an override naming such a rule, or an unknown rule, is refused. A
finding that cites more than one claim (a G-06 merge) cannot be overridden either. An override
that applies to nothing is listed in the report with the reason, never applied silently. A reason
may not start like a spreadsheet formula or hold control characters or the Unicode line separators
U+0085, U+2028 and U+2029, since it is written to CSV. A cap is shown as its exact value, with
no exponent or trailing zero: `1e9` shows as 1000000000.
"""

import csv
import io
import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from bindline.cards.classes import unreadable
from bindline.cards.model import FROZEN_OWNERS
from bindline.gate.checks import Finding
from bindline.gate.headline import cited_claims
from bindline.gate.registry import InputRefused, Problem, Rule

FILE = "overrides.toml"
KEYS = {
    "rule_id", "bu", "region", "work_stream", "job_family", "quarter", "max_claimed_saving",
    "approver", "approver_role", "reason", "approved_at", "expires_at",
}  # fmt: skip
NOT_OVERRIDABLE = {"single_claim": "G-03 (double counting)", "conserves": "G-05 (totals)"}
APPROVER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@+-]{0,79}$", re.ASCII)
CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$", re.ASCII)
QUARTER = re.compile(r"^\d{4}-Q[1-4]$", re.ASCII)
INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", re.ASCII)
MAX_LIFE = timedelta(days=92)
MIN_REASON = 20
MAX_AMOUNT = Decimal(10) ** 9  # a cap above this is no cap
MAX_PLACES = 20  # 1e-50000000 would print 50 million digits (#230 m-2)
UNSAFE = re.compile(r"^[=+\-@]|[\x00-\x1f\x7f\x85\u2028\u2029]")  # a formula, a line break
COLUMNS = ["rule_id", "rule_owner", "bu", "region", "work_stream", "job_family", "quarter",
           "claim", "unit", "card_id", "finding", "max_claimed_saving", "approver",
           "approver_role", "override_reason", "approved_at", "expires_at", "run_id"]  # fmt: skip


@dataclass(frozen=True)
class Override:
    index: int
    rule_id: str
    cell: tuple[str, str, str, str]
    quarter: str
    max_claimed_saving: Decimal
    approver: str
    approver_role: str
    reason: str
    approved_at: datetime
    expires_at: datetime

    @property
    def where(self) -> str:
        return f"override {self.index}"

    @property
    def cap(self) -> str:
        """`max_claimed_saving` as text, its exact value with no exponent or trailing zero."""
        text = format(self.max_claimed_saving, "f")  # 1e9 is 1000000000 (#197 m-2)
        # no normalize(): it rounds past 28 significant digits (#228 m-1)
        return text.rstrip("0").rstrip(".") if "." in text else text


def load(folder: Path, rules: Sequence[Rule], owners: frozenset[str]) -> list[Override] | None:
    """The folder's overrides, or None without the file; `InputRefused` for any bad entry."""
    path = folder / FILE
    if path.is_symlink() and not path.exists():  # not read as "no file" (#226 pm-1, #230 m-3)
        raise InputRefused([Problem(FILE, "", "a link that does not resolve to a file")])
    if not path.exists():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    # ValueError: an integer past 4300 digits (#232 m-5)
    except (
        OSError,
        UnicodeDecodeError,
        tomllib.TOMLDecodeError,
        RecursionError,
        ValueError,
    ) as exc:
        why = f"not readable TOML ({unreadable(exc)})"  # in words, as elsewhere (#236 m-6)
        raise InputRefused([Problem(FILE, "", why)]) from None
    entries = data.get("override", [])
    if set(data) - {"override"} or not isinstance(entries, list):
        raise InputRefused([Problem(FILE, "", "needs [[override]] entries and nothing else")])
    by_id = {r.id: r for r in rules}
    out, problems = [], []
    for index, raw in enumerate(entries, start=1):
        found, bad = _entry(index, raw, by_id, owners)
        problems += [Problem(FILE, f"override {index}", why) for why in bad]
        out += [found] if found else []
    keys = [(o.rule_id, o.cell, o.quarter) for o in out]
    problems += [Problem(FILE, o.where, "another override names the same rule, cell and quarter")
                 for o in out if keys.count((o.rule_id, o.cell, o.quarter)) > 1]  # fmt: skip
    if problems:
        raise InputRefused(problems)
    return out


def _entry(
    index: int, raw: object, rules: Mapping[str, Rule], owners: frozenset[str]
) -> tuple[Override | None, list[str]]:
    if not isinstance(raw, dict):
        return None, ["not an [[override]] table"]
    bad = [f"{k} is not an override field" for k in sorted(set(raw) - KEYS)]
    bad += [f"missing {k}" for k in sorted(KEYS - set(raw))]
    if bad:
        return None, bad
    text = {k: raw[k] for k in KEYS if k != "max_claimed_saving"}
    bad += [f"{k} must be a quoted string" for k, v in sorted(text.items())
            if not isinstance(v, str)]  # fmt: skip
    if bad:
        return None, bad
    bad += _rule_problems(raw["rule_id"], rules) + _field_problems(raw, owners)
    amount = _amount(raw["max_claimed_saving"])
    if amount is None:
        bad.append(
            f"max_claimed_saving must be a number above 0 and at most 1e9, with at most "
            f"{MAX_PLACES} decimal places, trailing zeros aside"
        )
    instants = [_instant(raw[k]) for k in ("approved_at", "expires_at")]
    if None in instants:
        bad.append("approved_at and expires_at must be YYYY-MM-DDTHH:MM:SSZ")
    approved, expires = instants
    if approved and expires and not timedelta(0) < expires - approved <= MAX_LIFE:
        bad.append("expires_at must be after approved_at and at most 92 days later")
    if bad or amount is None or approved is None or expires is None:
        return None, bad
    cell = (raw["bu"], raw["region"], raw["work_stream"], raw["job_family"])
    return Override(index, raw["rule_id"], cell, raw["quarter"], amount, raw["approver"],
                    raw["approver_role"], raw["reason"].strip(), approved, expires), []  # fmt: skip


def _rule_problems(rule_id: str, rules: Mapping[str, Rule]) -> list[str]:
    rule = rules.get(rule_id)
    if rule is None:
        return [f"rule {rule_id!r} is not in the rules folder"]
    if rule.severity != "BLOCK":
        return [f"{rule.id} is a FLAG, which already does not block"]
    if rule.check in NOT_OVERRIDABLE:
        return [f"{rule.id} is {NOT_OVERRIDABLE[rule.check]}, which is arithmetic and cannot be "
                "overridden"]  # fmt: skip
    return []


def _field_problems(raw: Mapping[str, str], owners: frozenset[str]) -> list[str]:
    bad = [f"{k} is not a plan code" for k in ("bu", "region", "work_stream", "job_family")
           if not CODE.fullmatch(raw[k])]  # fmt: skip
    if not QUARTER.fullmatch(raw["quarter"]):
        bad.append("quarter is not YYYY-Qn")
    if not APPROVER.fullmatch(raw["approver"]):
        bad.append("approver is not a staff identifier (no spaces: an ID, not a name)")
    if raw["approver_role"] not in FROZEN_OWNERS and raw["approver_role"] not in owners:
        bad.append(f"approver_role {raw['approver_role']!r} is not a known owner role")
    if len(raw["reason"].strip()) < MIN_REASON:
        bad.append(f"reason needs at least {MIN_REASON} characters")
    if UNSAFE.search(raw["reason"].strip()):
        bad.append("reason may not start with = + - @ or hold control characters or line breaks")
    return bad


def _amount(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        found = Decimal(str(value))  # str() of a 4300-digit int raises ValueError (#232 m-5)
    except (InvalidOperation, ValueError):
        return None
    if not (found.is_finite() and 0 < found <= MAX_AMOUNT):
        return None
    return found if _places(found) <= MAX_PLACES else None


def _places(amount: Decimal) -> int:
    """Decimal places `amount` needs, trailing zeros aside: 4.50 needs 1, 1e-9 needs 9."""
    _, digits, exponent = amount.as_tuple()
    if not isinstance(exponent, int):  # not finite; the caller refuses it first
        return MAX_PLACES + 1
    zeros = len(digits) - len("".join(map(str, digits)).rstrip("0"))
    return max(0, -(exponent + zeros))


def _instant(value: str) -> datetime | None:
    if not INSTANT.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


@dataclass(frozen=True)
class Applied:
    finding: Finding
    override: Override


def apply(
    findings: Sequence[Finding], overrides: Sequence[Override], as_of: datetime
) -> tuple[list[Finding], list[Applied], list[tuple[Override, str]]]:
    """The findings left, the overridden ones, and each override not applied with why."""
    kept: list[Finding] = []
    applied: list[Applied] = []
    why: dict[int, str] = {}
    for found in findings:
        claims = cited_claims(found)
        match = None
        if found.severity == "BLOCK" and len(claims) == 1:
            row = claims[0]
            for o in overrides:
                if (o.rule_id, o.cell, o.quarter) != (found.rule.id, row.key, row.quarter):
                    continue
                if not o.approved_at <= as_of < o.expires_at:
                    why[o.index] = "not live at as_of"
                elif row.claimed_saving > o.max_claimed_saving:
                    why[o.index] = f"the claim is {row.claimed_saving}, above its maximum"
                elif o.approver_role == row.claim_owner:
                    why[o.index] = "the approver role is the claim owner"
                else:
                    match = o
                    break
        if match:
            applied.append(Applied(found, match))
        else:
            kept.append(found)
    used = {a.override.index for a in applied}
    unused = [(o, why.get(o.index, "matches no blocked claim"))
              for o in overrides if o.index not in used]  # fmt: skip
    return kept, applied, unused


def csv_bytes(applied: Sequence[Applied], unit: str, run_id: str) -> bytes:
    """`overridden_claims.csv`: one line per overridden finding, with its approver."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for item in applied:
        f, o = item.finding, item.override
        (row,) = cited_claims(f)
        stamps = [f"{t:%Y-%m-%dT%H:%M:%SZ}" for t in (o.approved_at, o.expires_at)]
        claim = [*row.key, row.quarter, str(row.claimed_saving), unit, ";".join(f.cards)]
        approval = [o.cap, o.approver, o.approver_role, o.reason, *stamps]
        writer.writerow([f.rule.id, f.rule.owner, *claim, f.reason, *approval, run_id])
    return out.getvalue().encode("utf-8")
