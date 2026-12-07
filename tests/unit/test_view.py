"""Tests for src/bindline/view.py, IDs VW-01..VW-17 (`bindline view`, S16-5, ADR-0038).

Every run is the README quickstart (synthetic cards and plan) into pytest's tmp_path. No seed.
"""

import csv
import hashlib
import io
import json
import re
import shutil
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest

from bindline.cli import main
from bindline.gate.checks import Context, evaluate
from bindline.gate.headline import cited_claims, dispositions
from bindline.gate.plan import parse_plan
from bindline.gate.registry import (
    load_cards,
    load_events,
    load_reviewed,
    load_rules,
    load_task_map,
    load_vocabulary,
)
from bindline.gate.run import OUTPUTS, OVERRIDDEN
from bindline.view import BRIDGE

QS = Path(__file__).resolve().parents[2] / "examples" / "quickstart"


@pytest.fixture
def out(tmp_path: Path) -> Path:
    folder = tmp_path / "out"
    assert main(["check", str(QS / "plan.csv"), "--cards", str(QS / "cards"),
                 "--rules", str(QS / "rules"), "--as-of", "2026-12-01T00:00:00Z",
                 "--out", str(folder)]) == 20  # fmt: skip
    return folder


def view(folder: Path, *extra: str) -> tuple[int, str]:
    code = main(["view", str(folder), *extra])
    page = folder / "view.html"
    return code, page.read_text(encoding="utf-8") if page.is_file() else ""


def lines(folder: Path) -> list[dict[str, str]]:
    with (folder / "blocked_claims.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verdicts(rows: list[dict[str, str]]) -> dict[str, tuple[str, str]]:
    """Each cited claim's key, verdict (BLOCK beats FLAG) and claimed saving, from the CSV."""
    out: dict[str, tuple[str, str]] = {}
    for r in rows:
        key = f"{r['bu']}/{r['region']}/{r['work_stream']}/{r['job_family']} {r['quarter']}"
        severity = "BLOCK" if "BLOCK" in (r["severity"], out.get(key, ("",))[0]) else "FLAG"
        out[key] = (severity, r["claim"])
    return out


def test_vw01_the_headline_counts_match_blocked_claims_csv(out: Path) -> None:
    rows = lines(out)
    code, page = view(out)
    assert code == 0
    severity = Counter(r["severity"] for r in rows)
    claims = verdicts(rows)
    per = Counter(v for v, _ in claims.values())
    saving = {s: sum(int(c) for v, c in claims.values() if v == s) for s in ("BLOCK", "FLAG")}
    for label, value in [("Status", "blocked"), ("Lines in blocked_claims.csv", len(rows)),
                         ("BLOCK lines", severity["BLOCK"]), ("FLAG lines", severity["FLAG"]),
                         ("Claims blocked", per["BLOCK"]),
                         ("Claims flagged, not blocked", per["FLAG"]),
                         ("Claimed saving on blocked claims", saving["BLOCK"]),
                         ("Claimed saving on flagged claims", saving["FLAG"])]:  # fmt: skip
        assert f'<td>{label}</td><td class="n">{value}</td>' in page
    assert (severity["BLOCK"], severity["FLAG"], per["BLOCK"], per["FLAG"]) == (7, 2, 6, 1)
    # the gate's own totals row (blocked 13, flagged 2 of 17 claimed) carried over unchanged
    assert '<td class="n">17</td><td class="n">13</td><td class="n">2</td>' in page
    assert saving == {"BLOCK": 13, "FLAG": 2}


def test_vw02_every_claim_has_its_verdict_and_every_cited_card_its_grade_and_expiry(
    out: Path,
) -> None:
    rows = lines(out)
    _, page = view(out)
    for key, (verdict, saving) in verdicts(rows).items():
        assert (
            f'<td class="{verdict}">{verdict}</td><td>{key}</td><td class="n">{saving} FTE' in page
        )
    assert '<td class="BLOCK">BLOCK</td><td>FIN-OPS/EU/triage/agent 2027-Q1</td>' in page  # mixed
    for r in rows:
        assert r["to_clear"].replace("'", "&#x27;") in page
        cards = (r[c].split(";") for c in ("card_id", "grade", "expires_at"))
        for card, grade, expiry in zip(*cards, strict=True):
            if card:
                assert f"<tr><td>{card}</td><td>{grade}</td><td>{expiry}</td>" in page
    assert "<td>C-0004</td><td>LAB</td><td>2026-11-01T00:00:00Z</td><td>expired</td>" in page
    assert ("<td>C-0001</td><td>LAB</td><td>2027-01-18T00:00:00Z</td>"
            "<td>not expired at as_of</td>") in page  # fmt: skip
    assert "measured_at is not checked here" in page


def test_vw03_every_value_from_the_run_is_escaped(out: Path) -> None:
    rows = lines(out)
    bad = "<script>alert(1)</script>"
    rows[0] |= {"work_stream": bad, "reason": bad, "to_clear": bad, "rule_id": bad,
                "card_id": '"><img src=x onerror=alert(1)>'}  # fmt: skip
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    (out / "blocked_claims.csv").write_text(text.getvalue(), encoding="utf-8")
    totals = (out / "blocked_claims.html").read_text(encoding="utf-8")
    (out / "blocked_claims.html").write_text(totals.replace("BU-OPS", bad), encoding="utf-8")
    code, page = view(out)
    assert code == 0
    assert "<script" not in page.lower()
    assert "<img" not in page.lower()
    assert page.count("&lt;script&gt;alert(1)&lt;/script&gt;") >= 5
    assert "DOES NOT MATCH" in page  # both edited outputs differ from the receipt
    assert '<p class="warn">2 output file(s) do not match' in page


def test_vw04_the_page_is_offline_deterministic_and_check_never_writes_it(out: Path) -> None:
    before = {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in OUTPUTS}
    assert sorted(p.name for p in out.iterdir()) == sorted(OUTPUTS)  # check wrote no view
    code, page = view(out)
    assert code == 0
    for ref in ("http://", "https://", "src=", "href=", "url(", "@import", "<script", "<svg"):
        assert ref not in page.lower()
    assert "matches" in page
    assert "DOES NOT MATCH" not in page
    assert "How to check these" in page
    first = (out / "view.html").read_bytes()
    assert view(out)[0] == 0
    assert (out / "view.html").read_bytes() == first
    assert {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in OUTPUTS} == before


@pytest.mark.parametrize(
    ("keep", "edit"),
    [
        pytest.param((), None, id="empty"),
        pytest.param(("receipt.json",), None, id="receipt-only"),
        pytest.param(OUTPUTS[:2], None, id="no-receipt"),
        pytest.param(OUTPUTS, ("receipt.json", "{not json"), id="bad-receipt"),
        pytest.param(OUTPUTS, ("receipt.json", "[]"), id="receipt-not-object"),
        pytest.param(OUTPUTS, ("blocked_claims.csv", "a,b\n1,2\n"), id="bad-csv-header"),
    ],
)
def test_vw05_a_missing_or_partial_folder_exits_40_and_writes_nothing(
    out: Path, tmp_path: Path, keep: tuple[str, ...], edit: tuple[str, str] | None,
    capsys: pytest.CaptureFixture[str],
) -> None:  # fmt: skip
    partial = tmp_path / "partial"
    partial.mkdir()
    for name in keep:
        shutil.copy(out / name, partial / name)
    if edit:
        (partial / edit[0]).write_text(edit[1], encoding="utf-8")
    capsys.readouterr()
    assert view(partial) == (40, "")
    assert capsys.readouterr().out.startswith("REFUSE view: ")
    assert view(tmp_path / "missing") == (40, "")


def test_vw06_the_page_never_overwrites_a_run_file_or_an_unwritable_path(
    out: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    receipt = (out / "receipt.json").read_bytes()
    capsys.readouterr()
    assert main(["view", str(out), "--page", str(out / "receipt.json")]) == 41
    assert capsys.readouterr().out.startswith("REFUSE view: --page must not overwrite")
    assert (out / "receipt.json").read_bytes() == receipt
    assert main(["view", str(out), "--page", str(out / "no-such-dir" / "v.html")]) == 41
    assert capsys.readouterr().out.startswith("REFUSE view: cannot write")
    target = out.parent / "elsewhere.html"
    assert main(["view", str(out), "--page", str(target)]) == 0
    assert target.is_file()
    assert not (out / "view.html").exists()


def test_vw08_a_symlinked_target_is_refused_and_the_page_is_a_regular_file(
    out: Path, tmp_path: Path
) -> None:
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    (out / "view.html").symlink_to(victim)
    assert main(["view", str(out)]) == 41
    assert victim.read_text(encoding="utf-8") == "keep me"
    assert (out / "view.html").is_symlink()
    (tmp_path / "linked").symlink_to(out, target_is_directory=True)
    assert main(["view", str(out), "--page", str(tmp_path / "linked" / "receipt.json")]) == 41
    (out / "view.html").unlink()
    assert main(["view", str(out)]) == 0
    page = out / "view.html"
    assert page.is_file()
    assert not page.is_symlink()
    assert not list(out.glob(".view.html.*"))  # no temp file left behind


def test_vw07_a_capacity_bridge_is_a_table_never_a_chart(out: Path) -> None:
    (out / "capacity_bridge.csv").write_text(
        "line,FTE\nbaseline,135\nsupported savings,2\nblocked by gate,13\n", encoding="utf-8"
    )
    _, page = view(out)
    heading = "<h2>Capacity Bridge (capacity_bridge.csv, not covered by the receipt)</h2>\n"
    bridge = page.split(heading)[1]
    assert bridge.startswith("<table><tr><th>line</th><th>FTE</th></tr>")
    assert "<tr><td>blocked by gate</td><td>13</td></tr>" in bridge
    assert not re.search(r"<(svg|canvas|img)\b", page)


def test_vw09_rows_that_are_not_claims_never_count_as_claims(tmp_path: Path) -> None:
    """Fable's repro on #275: the manager claim saved in a new 6-person cell that claims nothing,
    so a BU total (R-SUM-01) and a saved-in cell (R-CELL-01's second row) are cited too. The
    headline must agree with the gate's totals table and its own rule, `cited_claims`."""
    text = (QS / "plan.csv").read_text(encoding="utf-8")
    text = text.replace("/reconciliation/analyst,,", "/reconciliation/temp,,")
    plan = tmp_path / "plan.csv"
    plan.write_text(text + "cell,FIN-OPS,EU,reconciliation,temp,2027-Q1,6,FTE,6,0,,,,,,,,\n",
                    encoding="utf-8")  # fmt: skip
    folder, rules = tmp_path / "out", QS / "rules"
    assert main(["check", str(plan), "--cards", str(QS / "cards"), "--rules", str(rules),
                 "--as-of", "2026-12-01T00:00:00Z", "--out", str(folder)]) == 20  # fmt: skip
    vocab = load_vocabulary(rules / "task_classes.toml")
    ctx = Context(parse_plan(plan.read_bytes(), vocab.owners), load_cards(QS / "cards", vocab),
                  load_events(QS / "cards" / "events.csv"),
                  load_task_map(rules / "task_classes.toml"), datetime(2026, 12, 1, tzinfo=UTC),
                  load_reviewed(rules / "task_classes.toml"))  # fmt: skip
    findings = evaluate(ctx, load_rules(rules, vocab.owners))
    disposition = dispositions(ctx, findings)  # the gate's rule, through cited_claims
    claims = [r for r in ctx.plan.rows if r.is_claim]
    blocked = [r for r in claims if disposition[r.line] == "blocked"]
    flagged = [r for r in claims if disposition[r.line] == "flagged"]
    cited = {f"{'/'.join(r.key)} {r.quarter}" for f in findings for r in cited_claims(f)}
    gate = (folder / "blocked_claims.html").read_text(encoding="utf-8").split("</table>")[0]
    _, gate_blocked, gate_flagged, *_ = re.findall(r'<td class="n">([^<]*)</td>', gate)
    code, page = view(folder)
    assert code == 0
    assert (len(blocked), sum(r.claimed_saving for r in blocked), gate_blocked) == (5, 10, "10")
    assert sum(r.claimed_saving for r in flagged) == int(gate_flagged)
    for label, value in [("Claims blocked", len(blocked)), ("Claims flagged, not blocked",
                         len(flagged)), ("Claimed saving on blocked claims", gate_blocked),
                         ("Claimed saving on flagged claims", gate_flagged)]:  # fmt: skip
        assert f'<td>{label}</td><td class="n">{value}</td>' in page
    shown = re.findall(r'<td class="(?:BLOCK|FLAG)">(?:BLOCK|FLAG)</td><td>([^<]*)</td>', page)
    assert set(shown) == cited
    assert len(shown) == len(cited)
    assert "FIN-OPS/*/*/* 2027-Q1" not in cited
    assert "FIN-OPS/EU/reconciliation/temp 2027-Q1" not in cited
    others = page.split("<h2>Other rows cited")[1].split("<h2>")[0]
    assert "<td>BU total row</td><td>BLOCK</td><td>R-SUM-01</td><td>FIN-OPS/*/*/* 2027-Q1" in others
    assert ("<td>saved-in cell of a cell-size finding</td><td>BLOCK</td><td>R-CELL-01</td>"
            "<td>FIN-OPS/EU/reconciliation/temp 2027-Q1</td>") in others  # fmt: skip


def test_vw10_page_onto_any_run_file_is_refused_whatever_its_case(out: Path) -> None:
    for name in (OVERRIDDEN, BRIDGE):
        (out / name).write_text("x\n", encoding="utf-8")
    folds = (out / "RECEIPT.JSON").exists()  # case-insensitive, as macOS is by default
    for name in (*OUTPUTS, OVERRIDDEN, BRIDGE):
        before = (out / name).read_bytes()
        assert main(["view", str(out), "--page", str(out / name)]) == 41
        if folds:
            assert main(["view", str(out), "--page", str(out / name.upper())]) == 41
        assert (out / name).read_bytes() == before
    assert not (out / "view.html").exists()


def rewrite(folder: Path, rows: list[dict[str, str]]) -> None:
    """blocked_claims.csv with `rows`, the gate's header kept."""
    with (folder / "blocked_claims.csv").open(encoding="utf-8") as f:
        head = next(csv.reader(f))
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=head, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    (folder / "blocked_claims.csv").write_text(text.getvalue(), encoding="utf-8")


def receipt_with(folder: Path, **changes: object) -> None:
    receipt = json.loads((folder / "receipt.json").read_text(encoding="utf-8"))
    (folder / "receipt.json").write_text(json.dumps(receipt | changes), encoding="utf-8")


@pytest.mark.parametrize(
    "where", ["over-long-field", "extra-cell", "short-line", "over-long-bridge"]
)
def test_vw11_a_csv_the_reader_rejects_or_a_line_with_extra_or_missing_cells_exits_40(
    out: Path, where: str, capsys: pytest.CaptureFixture[str]
) -> None:
    claims = (out / "blocked_claims.csv").read_text(encoding="utf-8").splitlines()
    if where == "over-long-field":  # past csv.field_size_limit: csv.Error, not ValueError
        claims[1] = '"' + "x" * 200_000 + '"' + claims[1][claims[1].index(",") :]
        (out / "blocked_claims.csv").write_text("\n".join(claims) + "\n", encoding="utf-8")
    elif where == "extra-cell":
        claims[1] += ",surplus"
        (out / "blocked_claims.csv").write_text("\n".join(claims) + "\n", encoding="utf-8")
    elif where == "short-line":  # one cell too few: DictReader fills the last column with None
        rows = list(csv.reader(io.StringIO("\n".join(claims) + "\n")))
        rows[1] = rows[1][:-1]
        text = io.StringIO()
        csv.writer(text, lineterminator="\n").writerows(rows)
        (out / "blocked_claims.csv").write_text(text.getvalue(), encoding="utf-8")
    else:
        (out / BRIDGE).write_text("line,FTE\n" + "y" * 200_000 + ",1\n", encoding="utf-8")
    capsys.readouterr()
    assert view(out) == (40, "")
    assert capsys.readouterr().out.startswith("REFUSE view: ")


def test_vw12_an_output_the_receipt_does_not_list_is_a_mismatch(out: Path) -> None:
    receipt = json.loads((out / "receipt.json").read_text(encoding="utf-8"))
    outputs = dict(receipt["outputs"])
    del outputs["blocked_claims.csv"]
    receipt_with(out, outputs=outputs)
    _, page = view(out)
    assert '<td>blocked_claims.csv</td><td class="h">none</td><td>NOT IN THE RECEIPT</td>' in page
    assert '<p class="warn">1 output file(s) do not match' in page
    receipt_with(out, outputs={})
    _, page = view(out)
    assert '<p class="warn">2 output file(s) do not match' in page
    receipt_with(out, outputs=receipt["outputs"])
    (out / OVERRIDDEN).write_text("rule_id,claim\nR-1,2\n", encoding="utf-8")
    _, page = view(out)  # the gate always lists the overrides file it writes: unlisted, a mismatch
    assert "<h2>Overridden blocks (overridden_claims.csv, not covered by the receipt)</h2>" in page
    assert f'<td>{OVERRIDDEN}</td><td class="h">none</td><td>NOT IN THE RECEIPT</td>' in page
    assert '<p class="warn">1 output file(s) do not match' in page
    (out / OVERRIDDEN).unlink()
    (out / BRIDGE).write_text("line,FTE\nbaseline,135\n", encoding="utf-8")
    _, page = view(out)  # the bridge is never in the receipt: a note, not a mismatch
    assert "<h2>Capacity Bridge (capacity_bridge.csv, not covered by the receipt)</h2>" in page
    assert '<p class="warn">' not in page
    (out / BRIDGE).unlink()
    (out / OVERRIDDEN).write_text("rule_id,claim\nR-1,2\n", encoding="utf-8")
    digest = hashlib.sha256((out / OVERRIDDEN).read_bytes()).hexdigest()
    receipt_with(out, outputs=receipt["outputs"] | {OVERRIDDEN: digest})
    _, page = view(out)
    assert "<h2>Overridden blocks (overridden_claims.csv)</h2>" in page
    assert f'<td>{OVERRIDDEN}</td><td class="h">{digest}</td><td>matches</td>' in page


def test_vw13_the_page_gets_a_normal_files_mode_under_the_umask(out: Path, tmp_path: Path) -> None:
    """The page has the mode any new file gets under the current umask, read from a file this
    test creates (never os.umask), whatever the run files' own bits are. Under the usual umask
    022 this cannot tell a hard-coded 0644 from the umask mode; telling them apart would need a
    different umask, which this test may not set in-process (#279 m-2)."""
    probe = tmp_path / "probe"
    probe.write_bytes(b"")
    normal = probe.stat().st_mode & 0o777
    (out / "receipt.json").chmod(0o600)  # the page no longer copies the receipt's bits
    assert view(out)[0] == 0
    assert (out / "view.html").stat().st_mode & 0o777 == normal
    elsewhere = tmp_path / "elsewhere.html"
    assert main(["view", str(out), "--page", str(elsewhere)]) == 0
    assert elsewhere.stat().st_mode & 0o777 == normal


def test_vw17_a_file_already_at_the_temp_name_is_refused_and_left_alone(
    out: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The temp file is created exclusively under a name from the page's SHA-256: a file (or a
    link) already there exits 41, writes no page and is neither followed nor removed."""
    elsewhere = tmp_path / "elsewhere.html"
    assert main(["view", str(out), "--page", str(elsewhere)]) == 0
    digest = hashlib.sha256(elsewhere.read_bytes()).hexdigest()[:16]
    planted = out / f".view.html.{digest}.tmp"
    planted.write_text("not ours", encoding="utf-8")
    capsys.readouterr()
    assert view(out) == (41, "")
    said = capsys.readouterr().out
    assert said.startswith("REFUSE view: cannot write")
    assert str(planted) in said  # the refusal names the file to remove (#279 m-1)
    assert planted.read_text(encoding="utf-8") == "not ours"
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    planted.unlink()
    planted.symlink_to(victim)
    assert view(out) == (41, "")
    assert victim.read_text(encoding="utf-8") == "keep me"
    assert planted.is_symlink()


def test_vw14_a_flag_only_run_is_flagged_and_an_empty_run_has_no_findings(out: Path) -> None:
    rows = lines(out)
    flags = [r for r in rows if r["severity"] == "FLAG"]
    assert flags
    assert len(flags) < len(rows)
    rewrite(out, flags)
    _, page = view(out)
    assert '<td>Status</td><td class="n">flagged</td>' in page
    assert f'<td>FLAG lines</td><td class="n">{len(flags)}</td>' in page
    assert '<td>BLOCK lines</td><td class="n">0</td>' in page
    rewrite(out, [])
    _, page = view(out)
    assert '<td>Status</td><td class="n">no findings</td>' in page
    assert "blocked_claims.csv has no lines" in page


def test_vw15_a_card_expiring_exactly_at_as_of_is_expired(out: Path) -> None:
    """The gate's check is `expiry <= as_of` (gate/checks.py not_expired): the instant itself is
    expired, so the page must not call the card current."""
    as_of = json.loads((out / "receipt.json").read_text(encoding="utf-8"))["as_of"]
    rows = lines(out)
    for r in rows:
        r["expires_at"] = r["expires_at"].replace("2027-01-18T00:00:00Z", as_of)
    rewrite(out, rows)
    _, page = view(out)
    assert f"<td>C-0001</td><td>LAB</td><td>{as_of}</td><td>expired</td>" in page


def test_vw16_script_in_the_receipt_and_the_extra_tables_is_escaped(out: Path) -> None:
    bad = "<script>alert(1)</script>"
    receipt_with(out, run_id=bad, as_of=bad)
    (out / OVERRIDDEN).write_text(f"rule_id,reason\nR-1,{bad}\n", encoding="utf-8")
    (out / BRIDGE).write_text(f"line,{bad}\n{bad},13\n", encoding="utf-8")
    code, page = view(out)
    assert code == 0
    assert "<script" not in page.lower()
    escaped = "&lt;script&gt;alert(1)&lt;/script&gt;"
    assert f"As of {escaped}. Run {escaped}." in page
    assert f"<td>R-1</td><td>{escaped}</td>" in page  # overridden
    assert f"<th>{escaped}</th>" in page  # bridge heading
    assert f"<td>{escaped}</td><td>13</td>" in page  # bridge row


def test_vw18_an_interrupt_between_create_and_rename_leaves_no_temp(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Ctrl-C after the temp file is created removes it, so a later run is not refused by a
    leftover hidden file (#279 m-1)."""

    def interrupted(_self: Path, _target: Path) -> Path:
        raise KeyboardInterrupt

    monkeypatch.setattr(Path, "replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        view(out)
    monkeypatch.undo()
    assert not list(out.glob(".view.html.*.tmp"))
    assert view(out)[0] == 0
