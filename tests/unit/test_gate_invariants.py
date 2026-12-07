"""The gate's property invariants (i), (iii) and (viii), IDs GI-01..GI-03 (design G-5, T6(i)).

Each runs 200 Hypothesis examples, pinned to seed 1022 (`docs/gate/invariants.md` names it), on
generated plans built from the committed example cards; (vii) is GP-06 in test_gate_plan.py. No
T5 or T6 seed is used. The plans draw redirected `saved_in` cells, missing BU totals and wrong
totals, so G-03, G-05, G-07's two-row lines and the BU-quarter line all occur; the instants span
every example card's expiry, and GI-02 also draws the events file.
"""

import csv
import io
import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from hypothesis import HealthCheck, event, given, seed, settings
from hypothesis import strategies as st

from bindline.cards.model import Event
from bindline.gate.checks import Context, evaluate
from bindline.gate.plan import OPTIONAL, REQUIRED, parse_plan
from bindline.gate.registry import Rule, load_cards
from bindline.gate.run import OUTPUTS, check

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "cards"
CARDS = load_cards(EXAMPLES)
MAP = {"intake": "recon.faulted", "triage": "ticket.triage", "review": "oss.pr-review"}
HEADER = list(REQUIRED + OPTIONAL)
CHECKS = ("not_expired", "grade_supports", "single_claim", "conserves", "cell_size_at_least")
RULES = [Rule(f"R-INV-{i:02d}", "FPA", "s", "c", "BLOCK", c, {}) for i, c in enumerate(CHECKS)]
RULES.append(Rule("R-INV-09", "FPA", "s", "c", "FLAG", "demand_basis_graded", {}))
RULES.append(Rule("R-INV-06", "FPA", "s", "c", "FLAG", "boundary_stable", {}))
DAYS = [(2026, 10, 22), (2026, 10, 26), (2026, 11, 1), (2027, 1, 17), (2027, 1, 18),
        (2027, 2, 1), (2027, 4, 1), (2027, 6, 1), (2027, 10, 25), (2027, 11, 1)]  # fmt: skip
INSTANTS = st.sampled_from([datetime(*day, tzinfo=UTC) for day in DAYS])
EVENTS = st.dictionaries(
    st.sampled_from(["performer_version_change", "protocol_change", "dataset_superseded"]),
    st.lists(INSTANTS, min_size=1, max_size=2).map(lambda xs: tuple(sorted(xs))),
    max_size=3,
)
EXAMPLE_COUNT = settings(max_examples=200, deadline=None,
                         suppress_health_check=[HealthCheck.too_slow])  # fmt: skip


def key(cell: dict[str, str]) -> str:
    return "/".join(cell[c] for c in ("bu", "region", "work_stream", "job_family"))


@st.composite
def plans(draw: st.DrawFn) -> list[list[str]]:
    """A schema-valid plan: one or two BUs, distinct cells, claims (some saved in another cell),
    totals right, wrong or missing. Each claim is at most its saved_in cell's headcount, which is
    also its baseline, so no plan is refused (G-1, F-2)."""
    bus, cells = draw(st.sampled_from([["BU1"], ["BU1", "BU2"]])), []
    for bu in bus:
        for family in draw(st.lists(st.sampled_from("abcd"), min_size=1, max_size=4, unique=True)):
            head = draw(st.integers(0, 30))
            saving = draw(st.integers(0, min(4, head)))  # at most the cell's headcount (F-2)
            cell = dict.fromkeys(HEADER, "") | {
                "row_type": "cell", "bu": bu, "region": "EU",
                "work_stream": draw(st.sampled_from(sorted(MAP))), "job_family": family,
                "quarter": "2027-Q1", "headcount": str(head), "unit": "FTE",
                "baseline": str(head), "claimed_saving": str(saving),
            }  # fmt: skip
            if saving:
                kind = draw(st.sampled_from(["hours-capacity", "fte-reduction"]))
                card = draw(st.sampled_from(["C-0001", "C-0002", "C-0003"]))
                cell |= {"claim_owner": "BU-OPS", "claim_type": kind, "card_ids": card}
                cell |= {"demand_basis": "C-0003"} if kind == "fte-reduction" else {}
            cells.append(cell)
    for cell in cells:
        if cell["claim_owner"] and draw(st.integers(0, 3)) == 0:
            room = [c for c in cells if int(c["headcount"]) >= int(cell["claimed_saving"])]
            cell["saved_in"] = draw(st.sampled_from([key(c) for c in room]))  # holds its own
    rows = []
    for bu in bus:
        mine = [c for c in cells if c["bu"] == bu]
        claims = [
            c for c in cells if c["claim_owner"] and (c["saved_in"] or key(c)).split("/")[0] == bu
        ]
        heads = sum(int(c["headcount"]) for c in mine) + draw(st.sampled_from([0, 0, 1]))
        total = dict.fromkeys(HEADER, "") | {
            "row_type": "bu_total", "bu": bu, "region": "*", "work_stream": "*",
            "job_family": "*", "quarter": "2027-Q1", "headcount": str(heads), "unit": "FTE",
            "baseline": str(sum(int(c["baseline"]) for c in mine)),
            "claimed_saving": str(sum(int(c["claimed_saving"]) for c in claims)),
        }  # fmt: skip
        rows += [total] if draw(st.integers(0, 5)) else []
        rows += mine
    return [[r[h] for h in HEADER] for r in rows]


def render(rows: list[list[str]]) -> bytes:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([HEADER, *rows])
    return out.getvalue().encode("utf-8")


def setup(folder: Path) -> tuple[Path, Path]:
    cards, rules = folder / "cards", folder / "rules"
    cards.mkdir()
    for path in EXAMPLES.glob("*.json"):
        (cards / path.name).write_bytes(path.read_bytes())
    (cards / "events.csv").write_text("event,instant\n", encoding="utf-8")
    rules.mkdir()
    (rules / "pass.csv").write_text("x\n", encoding="utf-8")
    (rules / "fail.csv").write_text("x\n", encoding="utf-8")
    (rules / "task_classes.toml").write_text(
        "[work_streams]\n" + "".join(f'{k} = "{v}"\n' for k, v in MAP.items()), encoding="utf-8"
    )
    body = "".join(
        f'[[rule]]\nid = "{r.id}"\nowner = "FPA"\nstatement = "s"\ncitation = "c"\n'
        f'severity = "{r.severity}"\ncheck = "{r.check}"\nparams = {{}}\n'
        'fixtures = ["pass.csv", "fail.csv"]\n'
        for r in RULES
    )
    (rules / "fpa.toml").write_text(body, encoding="utf-8")
    return cards, rules


@seed(1022)
@EXAMPLE_COUNT
@given(plans(), st.randoms(use_true_random=False), INSTANTS)
def test_gi01_invariant_i_row_order_leaves_every_output_byte_identical(
    rows: list[list[str]], rng: object, as_of: datetime
) -> None:
    shuffled = list(rows)
    rng.shuffle(shuffled)  # type: ignore[attr-defined]
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        cards, rules = setup(root)
        outputs = []
        for index, order in enumerate((rows, shuffled)):
            plan = root / f"plan{index}.csv"
            plan.write_bytes(render(order))
            assert check(plan, cards, rules, as_of, root / f"out{index}") in (0, 10, 20)
            outputs.append([(root / f"out{index}" / f).read_bytes() for f in OUTPUTS])
        assert outputs[0] == outputs[1]


@seed(1022)
@EXAMPLE_COUNT
@given(plans(), EVENTS, st.lists(INSTANTS, min_size=2, max_size=2, unique=True).map(sorted))
def test_gi02_invariant_iii_a_g01_block_never_disappears_later(
    rows: list[list[str]], events: dict[Event, tuple[datetime, ...]], when: list[datetime]
) -> None:
    """Cards and events fixed within an example; `as_of` moves from when[0] to when[1]."""
    plan = parse_plan(render(rows))
    expired = [r for r in RULES if r.check == "not_expired"]

    def blocks(instant: datetime) -> set[tuple[tuple[int, ...], tuple[str, ...]]]:
        found = evaluate(Context(plan, CARDS, events, MAP, instant), expired)
        return {(tuple(r.line for r in f.rows), f.cards) for f in found}

    early = blocks(when[0])
    event("G-01 blocks at the earlier instant" if early else "no G-01 block at the earlier instant")
    assert when[0] < when[1]  # Fable m1 on #77: never the same instant twice
    assert early <= blocks(when[1])


@seed(1022)
@EXAMPLE_COUNT
@given(plans(), INSTANTS)
def test_gi03_invariant_viii_every_line_cites_its_rule_and_a_card_or_a_cell(
    rows: list[list[str]], as_of: datetime
) -> None:
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        cards, rules = setup(root)
        (root / "plan.csv").write_bytes(render(rows))
        check(root / "plan.csv", cards, rules, as_of, root / "out")
        text = (root / "out" / "blocked_claims.csv").read_text(encoding="utf-8")
    lines = list(csv.DictReader(io.StringIO(text)))
    event(f"severities {sorted({line['severity'] for line in lines})}")
    event("a BU-quarter line" if any(line["region"] == "*" for line in lines) else "no BU line")
    for line in lines:
        assert line["rule_id"]
        assert line["rule_citation"]
        card = all(line[k] for k in ("card_id", "grade", "expires_at"))
        cell = all(line[k] for k in ("bu", "region", "work_stream", "job_family", "quarter"))
        assert card or cell
        assert line["run_id"]


# Gate step 6b: the same invariants on plans that carry reviewer pools, through `bindline check`
# on the frozen frontier (design G-7 step 6). Pools sit on `intake` cells only, so each is one
# task class (recon.faulted); C-0001 gains a rework rate so the adapter can place it, and the
# instants are those at which C-0001 is live.
POOL_RULES = [Rule("R-INV-14", "FPA", "s", "c", "BLOCK", "queue_region", {}),
              Rule("R-INV-18", "FPA", "s", "c", "FLAG", "inside_validated_region", {})]  # fmt: skip
POOL_INSTANTS = st.sampled_from(
    [datetime(*day, tzinfo=UTC) for day in DAYS if (2026, 10, 20) <= day < (2027, 1, 18)]
)
FTES, VOLUMES = ("1", "2", "4"), ("0", "1000", "5100", "8000", "30000")  # far to falling


@st.composite
def pooled_plans(draw: st.DrawFn) -> list[list[str]]:
    """A plan from `plans()` whose intake cells may carry pool P1 or P2, and whose intake cells
    without a claim may carry P3, which no claim's own cell names (the unchecked-pool line)."""
    rows = draw(plans())
    at = {h: i for i, h in enumerate(HEADER)}
    for row in rows:
        if row[at["row_type"]] == "cell" and row[at["work_stream"]] == "intake":
            unclaimed = row[at["claimed_saving"]] == "0"
            code = draw(st.sampled_from(["P3", "P3", ""] if unclaimed else ["", "P1", "P2"]))
            if code:
                row[at["reviewer_pool"]] = code
                row[at["planned_reviewer_fte"]] = draw(st.sampled_from(FTES))
                big = ("8000", "30000")  # P1 and P3 lean heavy, P2 light: falls and G-06 flips
                spread = big if code != "P2" else ("0", "1000")
                row[at["agent_volume"]] = draw(st.sampled_from([*spread, *VOLUMES]))
    return rows


def pooled_setup(folder: Path) -> tuple[Path, Path]:
    cards, rules = setup(folder)
    card = json.loads((cards / "C-0001.json").read_text(encoding="utf-8"))
    card["metrics"]["rework_rate"] = {"estimate": 0.1, "ci_low": 0.0552, "ci_high": 0.1744,
                                      "n": 100, "ci_method": "wilson"}  # fmt: skip
    (cards / "C-0001.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    body = "".join(
        f'[[rule]]\nid = "{r.id}"\nowner = "FPA"\nstatement = "s"\ncitation = "c"\n'
        f'severity = "{r.severity}"\ncheck = "{r.check}"\nparams = {{}}\n'
        'fixtures = ["pass.csv", "fail.csv"]\n'
        for r in POOL_RULES
    )
    (rules / "pools.toml").write_text(body, encoding="utf-8")
    return cards, rules


@seed(1022)
@EXAMPLE_COUNT
@given(pooled_plans(), st.randoms(use_true_random=False), POOL_INSTANTS)
def test_gi04_invariant_i_holds_with_reviewer_pools(
    rows: list[list[str]], rng: object, as_of: datetime
) -> None:
    shuffled = list(rows)
    rng.shuffle(shuffled)  # type: ignore[attr-defined]
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        cards, rules = pooled_setup(root)
        outputs = []
        for index, order in enumerate((rows, shuffled)):
            plan = root / f"plan{index}.csv"
            plan.write_bytes(render(order))
            assert check(plan, cards, rules, as_of, root / f"out{index}") in (0, 10, 20)
            outputs.append([(root / f"out{index}" / f).read_bytes() for f in OUTPUTS])
        assert outputs[0] == outputs[1]


@seed(1022)
@EXAMPLE_COUNT
@given(pooled_plans(), POOL_INSTANTS)
def test_gi05_invariant_viii_holds_with_reviewer_pools(
    rows: list[list[str]], as_of: datetime
) -> None:
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        cards, rules = pooled_setup(root)
        (root / "plan.csv").write_bytes(render(rows))
        assert check(root / "plan.csv", cards, rules, as_of, root / "out") in (0, 10, 20)
        text = (root / "out" / "blocked_claims.csv").read_text(encoding="utf-8")
    lines = list(csv.DictReader(io.StringIO(text)))
    for rule in ("R-INV-14", "R-INV-18", "R-INV-06"):
        event(f"{rule} lines" if any(x["rule_id"] == rule for x in lines) else f"no {rule} line")
    unchecked = any("unchecked pool" in x["reason"] for x in lines)
    event("an unchecked pool" if unchecked else "no unchecked pool")
    for line in lines:
        assert line["rule_id"]
        assert line["rule_citation"]
        card = all(line[k] for k in ("card_id", "grade", "expires_at"))
        cell = all(line[k] for k in ("bu", "region", "work_stream", "job_family", "quarter"))
        assert card or cell
        assert line["run_id"]
        if "unchecked pool" in line["reason"]:
            assert (line["bu"], line["work_stream"]) == ("*", "*")
