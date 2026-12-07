"""Tests for tools/t2/matrix.py, IDs MX-01..MX-10 (T2 lines 59-69).

Synthetic records only: no item is read and no model is called.
"""

import pytest
from tools.t2 import analysis, matrix
from tools.t2.matrix import Record

MODELS = ("haiku", "sonnet", "opus", "qwen", "gemma")
FAMILIES = {"haiku": "claude", "sonnet": "claude", "opus": "claude", "qwen": "q", "gemma": "g"}


def full(family: str, items: int, verdict: matrix.Verdict = "correct") -> list[Record]:
    return [Record(family, f"{family}:{i:03d}", m, "answer", verdict)
            for i in range(items) for m in MODELS]  # fmt: skip


def replace(records: list[Record], item: str, model: str, new: Record) -> list[Record]:
    return [new if (r.item, r.model) == (item, model) else r for r in records]


def ids(records: list[Record]) -> dict[str, list[str]]:
    """The scored item IDs the records cover, per task family."""
    out: dict[str, list[str]] = {"recon.faulted": [], "testgen.mutant": []}
    for r in records:
        if r.family in out and r.item not in out[r.family]:
            out[r.family].append(r.item)
    return out


def build(records: list[Record], **kwargs: object) -> dict[str, matrix.FamilyMatrix]:
    return matrix.build(records, MODELS, ids(records), **kwargs)  # type: ignore[arg-type]


def both(recon: list[Record], testgen: list[Record] | None = None) -> list[Record]:
    return recon + (testgen if testgen is not None else full("testgen.mutant", 3))


def test_mx01_a_faulted_call_removes_the_item_for_every_model_first() -> None:
    records = full("recon.faulted", 4)
    records = replace(records, "recon.faulted:001", "qwen",
                      Record("recon.faulted", "recon.faulted:001", "qwen", "fault"))  # fmt: skip
    records = replace(records, "recon.faulted:001", "haiku",
                      Record("recon.faulted", "recon.faulted:001", "haiku", "answer",
                             "cannot_run"))  # fmt: skip
    out = build(both(records))["recon.faulted"]
    assert out.removed == {"recon.faulted:001": "fault"}  # exclusion 1 is applied first
    assert out.items == ["recon.faulted:000", "recon.faulted:002", "recon.faulted:003"]
    assert all(len(v) == 3 for v in out.outcomes.values())


def test_mx02_an_item_whose_adjudication_cannot_run_is_removed_for_every_model() -> None:
    records = replace(full("recon.faulted", 3), "recon.faulted:002", "opus",
                      Record("recon.faulted", "recon.faulted:002", "opus", "answer",
                             "cannot_run"))  # fmt: skip
    out = build(both(records))["recon.faulted"]
    assert out.removed == {"recon.faulted:002": "adjudication cannot run"}
    assert out.items == ["recon.faulted:000", "recon.faulted:001"]


def test_mx03_time_outs_and_unparseable_answers_are_errors_and_counted() -> None:
    records = full("testgen.mutant", 3)
    late = Record("testgen.mutant", "testgen.mutant:000", "gemma", "timeout")
    records = replace(records, "testgen.mutant:000", "gemma", late)
    records = replace(records, "testgen.mutant:001", "gemma",
                      Record("testgen.mutant", "testgen.mutant:001", "gemma", "answer",
                             "unparseable"))  # fmt: skip
    records = replace(records, "testgen.mutant:002", "sonnet",
                      Record("testgen.mutant", "testgen.mutant:002", "sonnet", "answer",
                             "wrong"))  # fmt: skip
    out = build(full("recon.faulted", 2) + records)["testgen.mutant"]
    assert out.removed == {}
    assert out.outcomes["gemma"] == ["wrong", "unparseable", "correct"]
    assert out.outcomes["sonnet"] == ["correct", "correct", "wrong"]
    assert (out.timeouts["gemma"], out.unparseable["gemma"], out.timeouts["haiku"]) == (1, 1, 0)
    assert analysis.errors(out.outcomes["gemma"]) == [1, 1, 0]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda r: r[1:], "a record for every model"),
        (lambda r: [*r, r[0]], "one record per call"),
        (
            lambda r: [
                *r,
                Record("recon.faulted", "recon.faulted:000", "llama", "answer", "correct"),
            ],
            "not a pinned model",
        ),
        (
            lambda r: [*r, Record("recon.x", "x", "haiku", "answer", "correct")],
            "unknown task family",
        ),
        (
            lambda r: [
                Record("recon.faulted", "recon.faulted:000", "haiku", "timeout", "wrong"),
                *r[1:],
            ],
            "a verdict belongs to an answer only",
        ),
        (
            lambda r: [Record("recon.faulted", "recon.faulted:000", "haiku", "answer"), *r[1:]],
            "a verdict belongs to an answer only",
        ),
    ],
)
def test_mx04_malformed_records_are_refused(change: object, message: str) -> None:
    base = both(full("recon.faulted", 2))
    records = change(base)  # type: ignore[operator]
    with pytest.raises(ValueError, match=message):
        matrix.build(records, MODELS, ids(base))


def test_mx05_retained_items_are_sorted_and_feed_the_analysis_in_family_order() -> None:
    records = list(reversed(both(full("recon.faulted", 5, "wrong"))))
    records = [Record(r.family, r.item, r.model, r.outcome,
                      "correct" if r.model == "qwen" and r.item.endswith(("1", "3")) else r.verdict)
               for r in records]  # fmt: skip
    out = build(records)
    assert out["recon.faulted"].items == sorted(out["recon.faulted"].items)
    by_family = matrix.outcomes_by_family(out)
    assert tuple(by_family) == ("recon.faulted", "testgen.mutant")
    report = analysis.report(by_family["recon.faulted"], FAMILIES)
    assert report.primary.excluded == ["gemma", "haiku", "opus", "sonnet"]  # constant vectors


def test_mx06_an_unknown_outcome_or_verdict_is_refused() -> None:
    bad = [Record("recon.faulted", "recon.faulted:000", "haiku", "crash")]  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="unknown call outcome"):
        matrix.build(bad, MODELS, ids(bad))
    odd = [Record("recon.faulted", "recon.faulted:000", "haiku", "answer", "maybe")]  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="unknown verdict"):
        matrix.build(odd, MODELS, ids(odd))


# MX-07..MX-09: Fable on #161 (B-1, m-1..m-3).
def test_mx07_every_scored_item_needs_records_and_no_other_item_may_appear() -> None:
    records = both(full("recon.faulted", 3))
    expected = ids(records)
    gone = [r for r in records if r.item != "recon.faulted:001"]
    with pytest.raises(ValueError, match="items without records"):
        matrix.build(gone, MODELS, expected)
    with pytest.raises(ValueError, match="records for unlisted items"):
        matrix.build(records, MODELS, expected | {"recon.faulted": ["recon.faulted:000"]})
    with pytest.raises(ValueError, match="every task family"):
        matrix.build(records, MODELS, {"recon.faulted": expected["recon.faulted"]})
    with pytest.raises(ValueError, match="items without records"):
        matrix.build(full("testgen.mutant", 3), MODELS, expected)  # a family with no records


def test_mx08_an_item_whose_own_check_fails_is_removed_whatever_the_calls_did() -> None:
    records = full("recon.faulted", 3)
    records = [Record(r.family, r.item, r.model, "timeout") if r.item == "recon.faulted:002"
               else r for r in records]  # fmt: skip
    out = build(both(records), unadjudicable={"recon.faulted": ["recon.faulted:002"]})
    assert out["recon.faulted"].removed == {"recon.faulted:002": "adjudication cannot run"}
    assert out["recon.faulted"].timeouts == dict.fromkeys(MODELS, 0)  # removed: not counted
    with pytest.raises(ValueError, match="not scored"):
        build(both(records), unadjudicable={"recon.faulted": ["recon.faulted:099"]})


def test_mx09_counts_cover_retained_items_and_removed_items_are_sorted() -> None:
    records = full("recon.faulted", 4, "unparseable")
    records = replace(records, "recon.faulted:003", "qwen",
                      Record("recon.faulted", "recon.faulted:003", "qwen", "fault"))  # fmt: skip
    records = replace(records, "recon.faulted:000", "qwen",
                      Record("recon.faulted", "recon.faulted:000", "qwen", "answer",
                             "cannot_run"))  # fmt: skip
    out = build(both(list(reversed(records))))["recon.faulted"]
    assert list(out.removed) == [
        "recon.faulted:000",
        "recon.faulted:003",
    ]  # sorted, not found order
    assert out.unparseable == dict.fromkeys(MODELS, 2)  # not 4: removed items do not count
    both_reasons = build(both(records), unadjudicable={"recon.faulted": ["recon.faulted:003"]})
    assert both_reasons["recon.faulted"].removed["recon.faulted:003"] == "fault"  # line 60 first


def test_mx10_unknown_unadjudicable_families_and_repeated_ids_are_refused() -> None:
    records = both(full("recon.faulted", 2))
    with pytest.raises(ValueError, match="unknown task family"):
        build(records, unadjudicable={"recon.fault": ["recon.faulted:000"]})
    expected = ids(records)
    twice = expected | {"recon.faulted": [*expected["recon.faulted"], "recon.faulted:000"]}
    with pytest.raises(ValueError, match="listed twice"):
        matrix.build(records, MODELS, twice)
