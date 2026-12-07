"""T2 `recon.faulted` items (T2 line 6; docs/t2/generator-design.md, T2G-F1, F2 and F4).

An item is two record sets: A, the source, and B, a copy of A in a drawn order with exactly one
planted fault. Its reference names the fault as `"<kind> <id>"`. Each record is one CSV row
`id,date,account,amount` of synthetic values. Amounts are integer cents, so no float is formed.

Everything is drawn from the one generator with `rng.integers` only, in this order:
1. n, the number of records in A, from 12 to 24;
2. the n ids, R1000 to R9999; an id already taken is drawn again;
3. each record's day, account and amount, in row order;
4. B's order: Fisher-Yates over A, from the last position down;
5. the fault's kind, uniform over KINDS;
6. the target's position in A, for every kind but `extra`;
7. the fault's parameters, as `_plant` lists them for each kind.

No set or dict order reaches the bytes, so they do not depend on the hash seed (n-3 in the
design file's build notes).
"""

from dataclasses import dataclass, replace

import numpy as np

from tools.t2.items import item_bytes

FAMILY = "recon.faulted"
ACCOUNTS = ("cash", "sales", "rent", "fees", "payroll", "supplies", "travel", "interest")
KINDS = ("missing", "extra", "duplicate", "amount", "date", "account")
N_MIN, N_MAX = 12, 24
ID_MIN, ID_MAX = 1000, 9999
DAYS = 31  # 2026-01-01 to 2026-01-31
CENTS_MIN, CENTS_MAX = 100, 999_999  # 1.00 to 9999.99


@dataclass(frozen=True)
class Record:
    rid: int
    day: int
    account: str
    cents: int

    def row(self) -> str:
        amount = f"{self.cents // 100}.{self.cents % 100:02d}"
        return f"R{self.rid},2026-01-{self.day:02d},{self.account},{amount}"


def _int(rng: np.random.Generator, low: int, high: int) -> int:
    """One draw from low to high, both included."""
    return int(rng.integers(low, high + 1))


def _new_id(rng: np.random.Generator, taken: set[int]) -> int:
    while True:
        rid = _int(rng, ID_MIN, ID_MAX)
        if rid not in taken:
            return rid


def _record(rng: np.random.Generator, rid: int) -> Record:
    day = _int(rng, 1, DAYS)
    account = ACCOUNTS[_int(rng, 0, len(ACCOUNTS) - 1)]
    return Record(rid, day, account, _int(rng, CENTS_MIN, CENTS_MAX))


def _shuffle(rng: np.random.Generator, rows: list[Record]) -> list[Record]:
    out = list(rows)
    for i in range(len(out) - 1, 0, -1):
        j = _int(rng, 0, i)
        out[i], out[j] = out[j], out[i]
    return out


def mutate_amount(rng: np.random.Generator, cents: int) -> int:
    """Two adjacent unequal digits swapped, or one digit changed; the first digit stays non-zero.

    Draws: the variant (0 swap, 1 change); for a swap, the pair among the swappable ones; for a
    change, the position and then the new digit. A swap with no swappable pair becomes a change.
    """
    digits = str(cents)
    if _int(rng, 0, 1) == 0:
        pairs = [
            i
            for i in range(len(digits) - 1)
            if digits[i] != digits[i + 1] and not (i == 0 and digits[1] == "0")
        ]
        if pairs:
            i = pairs[_int(rng, 0, len(pairs) - 1)]
            return int(digits[:i] + digits[i + 1] + digits[i] + digits[i + 2 :])
    pos = _int(rng, 0, len(digits) - 1)
    choices = [d for d in "0123456789" if d != digits[pos] and not (pos == 0 and d == "0")]
    new = choices[_int(rng, 0, len(choices) - 1)]
    return int(digits[:pos] + new + digits[pos + 1 :])


def _plant(
    rng: np.random.Generator, kind: str, a: list[Record], b: list[Record]
) -> tuple[list[Record], int]:
    """B with the fault planted, and the id the reference names.

    Parameters drawn after the target, by kind:
    - `missing`: none; the target is removed from B.
    - `extra`: no target; a new id not in A, its day, account and amount, then its position in B.
    - `duplicate`: the position in B at which an identical copy of the target is inserted.
    - `amount`: as `mutate_amount`.
    - `date`: the shift of 1 to 3 days, then its sign (0 back, 1 forward); a sign that leaves the
      month is reversed.
    - `account`: the new account among the other seven, in ACCOUNTS order.
    """
    if kind == "extra":
        new = _record(rng, _new_id(rng, {r.rid for r in a}))
        b.insert(_int(rng, 0, len(b)), new)
        return b, new.rid
    target = a[_int(rng, 0, len(a) - 1)]
    at = b.index(target)
    if kind == "missing":
        del b[at]
    elif kind == "duplicate":
        b.insert(_int(rng, 0, len(b)), target)
    elif kind == "amount":
        b[at] = replace(target, cents=mutate_amount(rng, target.cents))
    elif kind == "date":
        shift = _int(rng, 1, 3)
        forward = _int(rng, 0, 1) == 1
        day = target.day + shift if forward else target.day - shift
        if not 1 <= day <= DAYS:
            day = target.day - shift if forward else target.day + shift
        b[at] = replace(target, day=day)
    else:
        others = [name for name in ACCOUNTS if name != target.account]
        b[at] = replace(target, account=others[_int(rng, 0, len(others) - 1)])
    return b, target.rid


def draw(rng: np.random.Generator) -> bytes:
    """One `recon.faulted` item's generator output bytes (a `tools.t2.items.Draw`)."""
    n = _int(rng, N_MIN, N_MAX)
    taken: set[int] = set()
    ids: list[int] = []
    for _ in range(n):
        ids.append(_new_id(rng, taken))
        taken.add(ids[-1])
    a = [_record(rng, rid) for rid in ids]
    b = _shuffle(rng, a)
    kind = KINDS[_int(rng, 0, len(KINDS) - 1)]
    b, rid = _plant(rng, kind, a, b)
    return item_bytes(
        {
            "family": FAMILY,
            "set_a": [r.row() for r in a],
            "set_b": [r.row() for r in b],
            "kind": kind,
            "reference": f"{kind} R{rid}",
        }
    )
