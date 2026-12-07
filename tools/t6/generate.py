"""T6(i) defect plans from seeds (`docs/t6/t6i-generator-design.md`, Part 1).

`python tools/t6/generate.py --seeds SEEDS.txt --out DIR` writes, for each seed in the file (one
per line), `DIR/<seed>/plan.csv` and `DIR/<seed>/truth.json`. The same seed always gives the same
bytes. Seed j of a run (j = seed mod 100) has class ceil(j / 5) for j from 1 to 40 and is clean
(class 0) for j from 41 to 50; any other j is a usage error.

Independent of the gate: it imports only the plan's column names and the frozen frontier's
`region`, and reads the pinned registry's JSON and the owner vocabulary itself. Each plant is
checked by its own predicates (`check`), written from the frozen definitions; a failure is a
generator bug (`GeneratorBugError`), caught by the tests on development seeds.
"""

import argparse
import csv
import io
import json
import math
import random
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from bindline.frontier import model
from bindline.gate.plan import OPTIONAL, REQUIRED

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "tools" / "t6" / "registry"
AS_OF, QUARTER = "2027-01-15T00:00:00Z", "2027-Q1"
HOURS = 487.5  # tools/t6/rules/frontier.toml
Z90 = 1.2815515655446004
STREAMS = {"recon": "recon.faulted", "testgen": "testgen.mutant", "pr-review": "oss.pr-review",
           "triage": "ticket.triage", "drafting": "doc.drafting"}  # fmt: skip
KINDS = (("live", 10), ("expired", 20), ("prior", 30), ("unknown", 40))  # card id bases
CARDS = {kind: {task: f"C-06{base + i}" for i, task in enumerate(STREAMS.values(), 1)}
         for kind, base in KINDS}  # fmt: skip
REGIONS = ("EU", "NA", "APAC", "LATAM")
FAMILIES = ("analyst", "lead", "clerk", "engineer", "agent", "specialist", "manager", "reviewer")
OWNERS = ("BU-OPS", "FPA", "FINOPS")
EXPECTED = {0: "PASS", 4: "FLAG", 8: "REFUSE"}  # every other class expects BLOCK
FLOOR, BAND, LOW, HIGH = 10, 0.05, 0.06, 0.39  # G-07's floor; G-04's band; claim shares
LOW_BEARING, DEV_LIMIT = 0.05, 5000  # G-02's load-bearing share (G-8); seeds below it (G-6)


class GeneratorBugError(AssertionError):
    """A plan that does not carry exactly its planted defect: a bug here, never a gate miss."""


@dataclass
class Cell:
    region: str
    stream: str
    family: str
    headcount: int
    claim: int = 0  # claimed saving, in FTE
    owner: str = ""
    card: str = ""
    saved_in: str = ""  # another cell's key, or "" for its own
    pool: str = ""
    fte: str = ""
    volume: int = 0


@dataclass
class Unit:
    bu: str
    cells: list[Cell]
    total_shift: int = 0  # class 5: the BU total's claimed saving moved off the cell sum


def class_of(seed: int) -> int:
    j = seed % 100
    if not 1 <= j <= 50:  # noqa: PLR2004 - fifty plans per run (T6 Data)
        raise ValueError(f"seed {seed}: seed mod 100 must be 1 to 50")
    return 0 if j > 40 else math.ceil(j / 5)  # noqa: PLR2004 - 40 defect plans


def _card(card_id: str) -> dict[str, object]:
    data: dict[str, object] = json.loads((REGISTRY / f"{card_id}.json").read_text("utf-8"))
    return data


def service(task: str) -> tuple[float, float]:
    """Mean review minutes and acceptance from the class's live card (design G-8 items 24-25)."""
    metrics = _card(CARDS["live"][task])["metrics"]
    assert isinstance(metrics, dict)  # noqa: S101
    median, p90 = float(metrics["verify_minutes_median"]), float(metrics["verify_minutes_p90"])
    sigma = math.log(p90 / median) / Z90
    return median * math.exp(sigma**2 / 2), 1 - float(metrics["rework_rate"]["estimate"])


def region(task: str, fte: float, volume: int) -> model.Region:
    """The frozen frontier's region for a pool, mapped as design G-8 items 24-27 say."""
    mean, accept = service(task)
    c = max(1, math.floor(fte))
    pool = model.Pool(c=c, s=mean * c / fte, cv=1.0, lam_h=0.0, p_h=1.0,
                      lam_a=volume / (HOURS * 60), p_a=accept)  # fmt: skip
    return model.region(pool)


def _volume(rng: random.Random, task: str, fte: float, rho: tuple[float, float]) -> int:
    mean, accept = service(task)
    return int(rng.uniform(*rho) * HOURS * 60 * accept * fte / mean)


def _shares(rng: random.Random, count: int) -> list[int]:
    for _ in range(200):
        amounts = [rng.randint(1, 6) for _ in range(count)]
        if all(LOW <= a / sum(amounts) <= HIGH for a in amounts):
            return amounts
    return [2] * count  # 1/count is within [LOW, HIGH] for 3 to 8 claims


def _unit(rng: random.Random, bu: str, *, anchors: bool) -> Unit:
    """One BU of 3 to 8 cells and at least 3 claims. The first BU always holds a claim alone on
    its pool and two claims of one work stream in two regions, so every plant has a place."""
    cells: list[Cell] = []
    groups: set[tuple[str, str]] = set()
    if anchors:
        r = rng.sample(REGIONS, 3)
        w = rng.sample(list(STREAMS), 2)
        for region_, stream in ((r[0], w[0]), (r[1], w[1]), (r[2], w[1])):
            cells.append(Cell(region_, stream, rng.choice(FAMILIES), 0, claim=1))
            groups.add((region_, stream))
    for _ in range(rng.randint(max(3, len(cells)), 8) - len(cells)):
        region_, stream = rng.choice(REGIONS), rng.choice(list(STREAMS))
        used = {c.family for c in cells if (c.region, c.stream) == (region_, stream)}
        free = [f for f in FAMILIES if f not in used]
        claim = (region_, stream) not in groups and (len(cells) < 3 or rng.random() < 0.6)  # noqa: PLR2004
        cells.append(Cell(region_, stream, rng.choice(free), 0, claim=int(claim)))
    claims = [c for c in cells if c.claim]
    for cell, amount in zip(claims, _shares(rng, len(claims)), strict=True):
        cell.claim, cell.owner = amount, rng.choice(OWNERS)
        cell.card = CARDS["live"][STREAMS[cell.stream]]
    for cell in cells:
        cell.headcount = rng.randint(FLOOR, 60)
    for index, cell in enumerate(cells):
        if (anchors and index == 0) or rng.random() < 0.3:  # noqa: PLR2004
            cell.pool, cell.fte = f"P-{bu[-1]}{index + 1}", f"{rng.randint(10, 60) / 10:.1f}"
    if anchors:  # a non-claim cell of the anchor's stream may share its pool
        mates = [c for c in cells[1:] if not c.claim and c.stream == cells[0].stream]
        if mates and rng.random() < 0.5:  # noqa: PLR2004
            mates[0].pool, mates[0].fte = cells[0].pool, mates[0].fte or "1.0"
    for code in sorted({c.pool for c in cells if c.pool}):
        members = [c for c in cells if c.pool == code]
        fte = sum(float(c.fte) for c in members)
        total = _volume(rng, STREAMS[members[0].stream], fte, (0.3, 0.85))
        for c in members:
            c.volume = round(total * float(c.fte) / fte)
    return Unit(bu, cells)


def _key(unit: Unit, cell: Cell) -> str:
    return f"{unit.bu}/{cell.region}/{cell.stream}/{cell.family}"


def _carried(units: list[Unit]) -> dict[str, int]:
    """Claims per pool code: how many claims' saved_in cells carry it."""
    cells = {_key(u, c): c for u in units for c in u.cells}
    count: dict[str, int] = {}
    for u in units:
        for c in u.cells:
            if c.claim and (pool := cells[c.saved_in or _key(u, c)].pool):
                count[pool] = count.get(pool, 0) + 1
    return count


def _alone(unit: Unit, cell: Cell) -> bool:
    """A claim with no job-family sibling claim in its BU, region, work stream and quarter."""
    return not any(o is not cell and o.claim and (o.region, o.stream) == (cell.region, cell.stream)
                   for o in unit.cells)  # fmt: skip


def plant(rng: random.Random, units: list[Unit], kind: int) -> list[tuple[Unit, Cell | None]]:
    """Plant class `kind` and return its planted set: cells, or (unit, None) for a BU total."""
    claims = [(u, c) for u in units for c in u.cells if c.claim]
    alone = [(u, c) for u, c in claims if _alone(u, c)]
    if kind in (1, 2, 7):
        u, c = rng.choice(alone)
        c.card = CARDS[{1: "expired", 2: "prior", 7: "unknown"}[kind]][STREAMS[c.stream]]
        return [(u, c)]
    if kind == 3:  # noqa: PLR2004
        pairs = [(u, x, y) for u, x in claims for v, y in claims
                 if u is v and x is not y and x.stream == y.stream]  # fmt: skip
        u, x, y = rng.choice(pairs)
        y.saved_in = _key(u, x)
        return [(u, x), (u, y)]
    if kind == 4:  # noqa: PLR2004
        carried = _carried(units)
        u, c = rng.choice([(u, c) for u, c in alone if c.pool and carried[c.pool] == 1])
        members = [m for v in units for m in v.cells if m.pool == c.pool]
        fte = sum(float(m.fte) for m in members)
        total = _volume(rng, STREAMS[c.stream], fte, (1.1, 1.6))
        for m in members:
            m.volume = round(total * float(m.fte) / fte)
        return [(u, c)]
    if kind == 5:  # noqa: PLR2004
        u = rng.choice(units)
        u.total_shift = rng.randint(1, 3)
        return [(u, None)]
    u, c = rng.choice(claims)
    if kind == 6:  # noqa: PLR2004
        c.headcount = rng.randint(max(c.claim, 2), FLOOR - 1)
    else:  # class 8
        c.owner = "Finance team"
    return [(u, c)]


def rows(units: list[Unit]) -> list[dict[str, str]]:
    out = []
    for u in units:
        head = sum(c.headcount for c in u.cells)
        claimed = sum(c.claim for c in u.cells) + u.total_shift
        out.append({"row_type": "bu_total", "bu": u.bu, "region": "*", "work_stream": "*",
                    "job_family": "*", "headcount": str(head), "baseline": str(head),
                    "claimed_saving": str(claimed)})  # fmt: skip
        for c in u.cells:
            row = {"row_type": "cell", "bu": u.bu, "region": c.region, "work_stream": c.stream,
                   "job_family": c.family, "headcount": str(c.headcount),
                   "baseline": str(c.headcount), "claimed_saving": str(c.claim)}  # fmt: skip
            if c.claim:
                row |= {"claim_owner": c.owner, "claim_type": "hours-capacity",
                        "card_ids": c.card, "saved_in": c.saved_in}  # fmt: skip
            if c.pool:
                row |= {"reviewer_pool": c.pool, "planned_reviewer_fte": c.fte,
                        "agent_volume": str(c.volume)}  # fmt: skip
            out.append(row)
    return [{"quarter": QUARTER, "unit": "FTE"} | r for r in out]


def build(seed: int) -> tuple[bytes, bytes]:
    """`plan.csv` and `truth.json` for one seed."""
    kind = class_of(seed)
    rng = random.Random(seed)  # noqa: S311 - a reproducible plan from its seed, not a secret
    units = [_unit(rng, f"BU-{'ABC'[i]}", anchors=i == 0) for i in range(rng.randint(1, 3))]
    planted = plant(rng, units, kind) if kind else []
    table = rows(units)
    keys = [(u.bu, "*", "*", "*") if c is None else (u.bu, c.region, c.stream, c.family)
            for u, c in planted]  # fmt: skip
    where = [(r["bu"], r["region"], r["work_stream"], r["job_family"]) for r in table]
    lines = [i + 2 for i, key in enumerate(where) if key in keys]  # the header is line 1
    truth = {"seed": seed, "class": kind, "expected": EXPECTED.get(kind, "BLOCK"),
             "as_of": AS_OF, "planted": [[*k, QUARTER] for k in keys], "lines": lines}  # fmt: skip
    check(table, truth)
    out = io.StringIO()
    writer = csv.DictWriter(out, (*REQUIRED, *OPTIONAL), restval="", lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    return out.getvalue().encode("utf-8"), (json.dumps(truth, indent=2) + "\n").encode("utf-8")


def _owners() -> set[str]:
    text = (REPO / "vocab" / "owner_role.yaml").read_text("utf-8")
    return set(re.findall(r"^  - id: (\S+)$", text, re.MULTILINE))


def _instant(text: object) -> datetime:
    return datetime.fromisoformat(str(text))  # COMMON §1 instants: UTC, with Z


def _is_claim(row: dict[str, str]) -> bool:
    """A claim is a cell row with a claimed saving above 0 (`gate.plan`'s definition)."""
    return row["row_type"] == "cell" and int(row["claimed_saving"]) > 0


def _defects(row: dict[str, str], owners: set[str]) -> set[str]:
    """Which plant classes this one cell row shows, by the frozen definitions."""
    found: set[str] = set()
    if _is_claim(row):
        card = _card(row["card_ids"])
        stream = row["saved_in"].split("/")[2] if row["saved_in"] else row["work_stream"]
        task = STREAMS[stream]
        if card["task_class"] != task:
            found.add("wrong-class")
        if _instant(card["expires_at"]) <= _instant(AS_OF):
            found.add("1")
        perf = card["performer"]
        assert isinstance(perf, dict)  # noqa: S101
        if card["grade"] == "PRIOR":
            found.add("2")
        elif perf["version_status"] == "unknown":
            found.add("7")
        if row["claim_owner"] not in owners:
            found.add("8")
        if int(row["headcount"]) < FLOOR:
            found.add("6")
    return found


def check(table: list[dict[str, str]], truth: dict[str, object]) -> None:
    """Independent predicates: the planted set shows its defect and nothing else shows any."""
    kind, owners = truth["class"], _owners()
    planted = {tuple(p[:4]) for p in truth["planted"]}  # type: ignore[attr-defined]
    problems = []
    for row in table:
        key = (row["bu"], row["region"], row["work_stream"], row["job_family"])
        found = _defects(row, owners) if row["row_type"] == "cell" else set()
        want = {str(kind)} if key in planted and kind in (1, 2, 6, 7, 8) else set()
        if found != want:
            problems.append(f"{key}: shows {sorted(found)}, planted {sorted(want)}")
    for bu in {r["bu"] for r in table}:
        mine = [r for r in table if r["bu"] == bu]
        cells = [r for r in mine if r["row_type"] == "cell"]
        total = next(r for r in mine if r["row_type"] == "bu_total")
        sums = [sum(int(r[c]) for r in cells) for c in ("headcount", "baseline", "claimed_saving")]
        off = sums != [int(total[c]) for c in ("headcount", "baseline", "claimed_saving")]
        if off != (kind == 5 and (bu, "*", "*", "*") in planted):  # noqa: PLR2004
            problems.append(f"{bu}: totals off is {off}")
    targets: dict[str, int] = {}
    for r in table:
        if _is_claim(r):
            target = r["saved_in"] or "/".join((r["bu"], r["region"], r["work_stream"],
                                                r["job_family"]))  # fmt: skip
            targets[target] = targets.get(target, 0) + 1
    if (max(targets.values()) > 1) != (kind == 3):  # noqa: PLR2004
        problems.append("a cell carries two claims outside class 3, or none does in it")
    problems += _pools(table, kind, planted) + _placement(table, kind, planted)
    if problems:
        raise GeneratorBugError(f"seed {truth['seed']}: " + "; ".join(problems))


def _pools(table: list[dict[str, str]], kind: object, planted: set[tuple[str, ...]]) -> list[str]:
    """Each pool is of one class and outside the falling region by more than the band, except
    class 4's planted pool, which is falling; so is every job-family merge of claim pools."""
    pools: dict[str, list[dict[str, str]]] = {}
    for r in table:
        if r.get("reviewer_pool"):
            pools.setdefault(r["reviewer_pool"], []).append(r)
    bad = []

    def place(rows_: list[dict[str, str]]) -> model.Region:
        tasks = {STREAMS[r["work_stream"]] for r in rows_}
        if len(tasks) != 1:
            bad.append(f"pool rows {[r['job_family'] for r in rows_]} mix task classes")
        fte = sum(float(r["planned_reviewer_fte"]) for r in rows_)
        return region(tasks.pop(), fte, sum(int(r["agent_volume"]) for r in rows_))

    for code, members in pools.items():
        here = place(members)
        falling = kind == 4 and any(  # noqa: PLR2004
            (r["bu"], r["region"], r["work_stream"], r["job_family"]) in planted for r in members
        )
        if (here.falling, here.falling or here.distance > BAND) != (falling, True):
            bad.append(f"pool {code}: region {here}")
    cell = {"/".join((r["bu"], r["region"], r["work_stream"], r["job_family"])): r for r in table}
    groups: dict[tuple[str, ...], set[str]] = {}
    for r in table:
        if _is_claim(r):
            target = cell[r["saved_in"]] if r["saved_in"] else r
            if target.get("reviewer_pool"):
                stem = (target["bu"], target["region"], target["work_stream"])
                groups.setdefault(stem, set()).add(target["reviewer_pool"])
    for group, codes in groups.items():
        parts = any(place(pools[c]).falling for c in sorted(codes))
        if len(codes) > 1 and place([m for c in sorted(codes) for m in pools[c]]).falling != parts:
            bad.append(f"merging {group}'s pools flips G-04")
    return bad


def _placement(
    table: list[dict[str, str]], kind: object, planted: set[tuple[str, ...]]
) -> list[str]:
    """Where the plant sits (design, The plants): classes 1, 2, 4 and 7 on a claim with no
    job-family sibling claim; classes 2 and 7 load-bearing, at least 5% of the BU line; class 3's
    doubled cell carried by the planted pair; class 4's pool carrying exactly that one claim."""
    claims = [r for r in table if _is_claim(r)]
    rows = [
        r for r in claims if (r["bu"], r["region"], r["work_stream"], r["job_family"]) in planted
    ]
    bad = []
    if kind in (1, 2, 4, 7):
        bad += [f"{r['job_family']} has a sibling claim" for r in rows if sum(
            (o["bu"], o["region"], o["work_stream"]) == (r["bu"], r["region"], r["work_stream"])
            for o in claims) > 1]  # fmt: skip
    if kind in (2, 7):
        line = {bu: sum(int(o["claimed_saving"]) for o in claims if o["bu"] == bu)
                for bu in {r["bu"] for r in rows}}  # fmt: skip
        bad += [f"{r['job_family']} is not load-bearing" for r in rows
                if int(r["claimed_saving"]) < LOW_BEARING * line[r["bu"]]]  # fmt: skip
    if kind == 3:  # noqa: PLR2004
        doubled = {r["saved_in"] for r in rows if r["saved_in"]}
        targets = {"/".join((r["bu"], r["region"], r["work_stream"], r["job_family"]))
                   for r in rows if not r["saved_in"]}  # fmt: skip
        if len(rows) != 2 or doubled != targets:  # noqa: PLR2004
            bad.append("class 3's doubled cell is not carried by the planted pair")
    if kind == 4:  # noqa: PLR2004
        codes = {r.get("reviewer_pool", "") for r in rows}
        carriers = [o for o in claims if not o["saved_in"] and o.get("reviewer_pool", "") in codes]
        if len(rows) != 1 or "" in codes or len(carriers) != 1:
            bad.append("class 4's pool does not carry exactly one claim")
    return bad


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--seeds", type=Path, required=True, help="one seed per line")
    parser.add_argument("--out", type=Path, required=True, help="an empty or new folder")
    args = parser.parse_args(argv)
    try:
        seeds = [int(s) for s in args.seeds.read_text("utf-8").split()]
        for seed in seeds:
            class_of(seed)
            if not 0 < seed < DEV_LIMIT:  # scored seeds go through tools/t6/run.py only
                raise ValueError(f"seed {seed}: this command takes development seeds, 1-4999")
        if len(set(seeds)) < len(seeds):
            raise ValueError("a seed is repeated")
    except (OSError, ValueError) as exc:
        sys.stdout.write(f"usage: {exc}\n")
        return 2
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        sys.stdout.write(f"usage: --out {args.out} is not empty\n")
        return 2
    for seed in seeds:
        plan, truth = build(seed)
        folder = args.out / str(seed)
        folder.mkdir(parents=True)
        (folder / "plan.csv").write_bytes(plan)
        (folder / "truth.json").write_bytes(truth)
    sys.stdout.write(f"generate: {len(seeds)} plans in {args.out}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
