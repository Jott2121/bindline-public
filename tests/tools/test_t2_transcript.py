"""Tests for tools/t2/transcript.py, IDs TR-01..TR-08 (docs/t2/hosted-cli-design.md, the
capture). Transcripts are built here; no CLI runs and no model is called."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from tools.t2 import transcript

SESSION = "0f1e2d3c-4b5a-4968-8776-655443322110"
EMAIL = "someone@example.invalid"
HOME = "/Users/someone"


def write(folder: Path, entries: list[Any], name: str = f"{SESSION}.jsonl") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text("".join((e if isinstance(e, str) else json.dumps(e)) + "\n" for e in entries))
    return path


def attach(kind: str, rendered: object = None, role: object = "system", **body: Any) -> Any:
    """An attachment entry in the CLI's shape: `rendered` is a list of messages."""
    shaped = [{"content": rendered}] if isinstance(rendered, str) else rendered
    extra = {} if rendered is None else {"rendered": shaped, "renderedRole": role}
    return {"type": "attachment", "attachment": {"type": kind, **body}, **extra}


def test_tr01_the_clis_folder_name() -> None:
    assert transcript.encode("/private/var/folders/x_y/T/t2.capture-1") == (
        "-private-var-folders-x-y-T-t2-capture-1")  # fmt: skip
    assert transcript.encode("/a" * 100) == "-a" * 100  # exactly 200 is kept
    assert transcript.encode("/a" * 100 + "b") is None  # the CLI would hash it


def test_tr02_candidates_cover_the_resolved_path(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    projects = tmp_path / "projects"
    names = [p.name for p in transcript.candidates(projects, link / "t2-1")]
    assert names == [transcript.encode(str(link / "t2-1")), transcript.encode(str(real / "t2-1"))]
    assert len(transcript.candidates(projects, real)) == 1
    with pytest.raises(transcript.GuardError, match="hashed"):
        transcript.candidates(projects, Path("/" + "a" * 250))


def test_tr03_the_one_transcript_the_call_made(tmp_path: Path) -> None:
    projects = tmp_path / "projects"
    folder = projects / "-tmp-t2"
    file = write(folder, [])
    assert transcript.transcript(projects, [folder, projects / "-private-tmp-t2"], SESSION) == file


@pytest.mark.parametrize("case", ["none", "two", "linked folder", "broken link", "not a child",
                                  "a file", "two files", "another session", "linked file",
                                  "a folder"])  # fmt: skip
def test_tr04_anything_else_is_refused_before_any_read(tmp_path: Path, case: str) -> None:
    projects, away = tmp_path / "projects", tmp_path / "away"
    folder, other, deeper = projects / "-tmp-t2", projects / "-private-tmp-t2", projects / "d" / "x"
    alien = "0f1e2d3c-4b5a-4968-8776-655443322111.jsonl"
    projects.mkdir()
    setup: dict[str, Any] = {
        "two": [(folder, None), (other, None)], "not a child": [(deeper, None)],
        "linked folder": [(away, None), (folder, away)], "broken link": [(folder, away)],
        "two files": [(folder, None), (folder, alien)], "another session": [(folder, alien)],
        "linked file": [(away, None), (folder, away / f"{SESSION}.jsonl")]}  # fmt: skip
    for path, extra in setup.get(case, []):
        if isinstance(extra, Path) and extra.name.endswith(".jsonl"):
            path.mkdir()
            (path / f"{SESSION}.jsonl").symlink_to(extra)
        elif isinstance(extra, Path):
            path.symlink_to(extra)
        else:
            write(path, [], name=extra or f"{SESSION}.jsonl")
    if case == "a file":
        folder.write_text("x")
    if case == "a folder":
        (folder / f"{SESSION}.jsonl").mkdir(parents=True)
    with pytest.raises(transcript.GuardError):
        transcript.transcript(projects, [deeper if case == "not a child" else folder, other],
                              SESSION)  # fmt: skip


def test_tr05_redaction() -> None:
    temp = "/private/var/folders/T/t2-1"
    text = (f"{HOME}/x, {HOME.upper()}, {temp}, {transcript.encode(temp)}, by someone, {EMAIL}, "
            f"o'brien@x.org, user@host, a%40b.c, id {SESSION}, {SESSION.replace('-', '')}, "
            "me")  # fmt: skip
    out = transcript.redact(text, [HOME, temp, str(transcript.encode(temp)), "someone", "me"])
    for private in (HOME, HOME.upper(), temp, "someone", "example.invalid", "brien", "host",
                    "b.c", SESSION, SESSION.replace("-", ""), "var-folders"):  # fmt: skip
        assert private not in out, private
    for placeholder in ("<email>", "<id>"):
        assert placeholder in out
    assert out.endswith(", me")  # a secret shorter than 3 characters is not replaced
    assert transcript.redact("ab cd", ["ab", "cd"]) == "ab cd"
    assert transcript.redact("abc xyz", ["xyz", "abc"]) == "<private-0> <private-1>"  # by order
    beside = transcript.redact(f"org_{SESSION}_x {SESSION.upper()}", [])
    assert beside == "org_<id>_x <id>"  # an underscore is no boundary
    assert transcript.redact('"Jo\\"e" Jose\u0301', ['Jo"e', "Jos\u00e9"]).count("<private") == 2


def test_tr06_each_allowlisted_kind_keeps_only_its_safe_text(tmp_path: Path) -> None:
    path = write(tmp_path / "f", [
        {"type": "user", "message": {"content": "READY"}},
        {"type": "user", "isMeta": True, "message": {"content": f"<reminder> {HOME}"}},
        attach("date", "Today's date is 2026-11-13.", date="2026-11-13"),
        attach("environment", f"cwd {HOME}/t2", snapshot={"workingDirectory": f"{HOME}/t2"}),
        attach("environment", None, snapshot={"workingDirectory": f"{HOME}/t2", "platform": "x",
               "additionalWorkingDirectories": [HOME], "osVersion": "Darwin 25", "shell": [HOME]}),
        attach("session_context", f"The user's email address is {EMAIL}. Use it for secret.",
               context={"userEmail": f"The user's email address is {EMAIL}. Use it for secret."}),
        attach("session_context", "project secret proj on main",
               context={"userEmail": EMAIL, "attachedProject": "secret proj"}),
        attach("model", "You are Claude.", identity={"modelId": "claude-haiku-5-5"}),
        attach("skill_listing", f"skills of someone at {HOME}", content="c", names=["a"]),
        attach("skill_listing", None, content="c", names=["a"], skillCount=1, digests=["secret"]),
        attach("deferred_tools_record", entries=[{"name": "Read", "description": "secret"}, 3],
               toolInputCopies=[{"a": 1}, {"b": 2}]),
        attach("prompt_snapshot", systemPrompt=["You are Claude Code."], cliPrefix="x",
               tools=[{"name": "Read", "input_schema": {}}, "Bash"], reminderFold=True,
               contextRendering="secret"),
        attach("prompt_snapshot", systemPrompt=[], tools="secret tools"),
        attach("credential_org", "org secret", organizationUuid=SESSION),
        {"type": "attachment", "attachment": {"type": 5}},
        {"type": "assistant", "message": {"content": "READY"}},
        {"type": "user", "message": {"content": "again"}},
        {"type": "system", "subtype": "x"},
        {"type": 7},
        "not json",
        "[1]",
        json.dumps({"type": "attachment", "attachment": {"type": "model"},
                    "rendered": [{"content": "line\u2028sep"}], "renderedRole": "system"},
                   ensure_ascii=False),
    ])  # fmt: skip
    out = transcript.read(path, own=("user", "assistant"), secrets=[HOME, "someone"])
    kinds = [e["kind"] for e in out]
    assert kinds == ["entry:user-meta", "date", "environment", "environment", "session_context",
                     "session_context", "model", "skill_listing", "skill_listing",
                     "deferred_tools_record", "prompt_snapshot", "prompt_snapshot",
                     "credential_org", "<no kind>", "entry:system", "entry:<no type>",
                     "unparsed line", "model", "own entries"]  # fmt: skip
    every = json.dumps(out)
    for private in (HOME, "someone", EMAIL, SESSION, "secret", "/t2", "Darwin", "description"):
        assert private not in every, private
    own = [{"content": "READY"}, {"content": "READY"}, {"content": "again"}]
    assert out[-1] == {"kind": "own entries", "count": 3,
                       "length": sum(len(json.dumps(m)) for m in own)}  # fmt: skip
    assert out[0]["length"] == len(json.dumps({"content": f"<reminder> {HOME}"}))
    org = out[12]
    assert set(org) == {"kind", "length", "role", "rendered_length"}  # its text is never kept
    assert out[1]["text"] == "Today's date is 2026-11-13."  # the rendered text, as sent
    assert json.loads(out[2]["text"]) == {"snapshot": {"workingDirectory": "<dir>"}}  # fields
    assert (out[1]["role"], out[1]["rendered_length"]) == ("system", 27)
    assert out[1]["length"] == len(json.dumps({"date": "2026-11-13", "type": "date"}))
    assert json.loads(out[3]["text"])["snapshot"] == {
        "workingDirectory": "<dir>", "platform": "x", "additionalWorkingDirectories": "<dir>",
        "osVersion": {"length": 11}, "shell": {"length": len(json.dumps([HOME]))}}  # fmt: skip
    assert json.loads(out[4]["text"]) == {"context": {"userEmail": "<email>"}}  # a sentence
    assert json.loads(out[5]["text"])["context"]["attachedProject"] == {"length": 13}
    assert json.loads(out[9]["text"]) == {"entries": {"names": ["Read", "<item>"], "count": 2},
                                          "toolInputCopies": 2}  # fmt: skip
    snap = json.loads(out[10]["text"])
    assert snap["tools"] == {"names": ["Read", "<item>"], "count": 2}
    assert set(snap) == {"systemPrompt", "cliPrefix", "tools"}
    assert json.loads(out[11]["text"])["tools"] == {"count": None, "type": "str"}
    assert out[17]["text"] == "line\u2028sep"  # one entry, not split at U+2028
    for e in out:
        if "text" in e:
            assert e["sha256"] == hashlib.sha256(e["text"].encode()).hexdigest()


def test_tr08_jeff_can_scrub_a_kind_to_its_lengths() -> None:
    entries = [{"kind": "model", "length": 5, "role": "system", "rendered_length": 3,
                "text": "x", "sha256": "y"},
               {"kind": "date", "length": 3, "text": "z"}]  # fmt: skip
    out = transcript.scrub(entries, "model")
    assert out == [{"kind": "model", "length": 5, "role": "system", "rendered_length": 3,
                    "scrubbed_by_jeff": True}, entries[1]]  # fmt: skip


def test_tr07_rendered_shapes_and_roles_fail_closed(tmp_path: Path) -> None:
    blocks = [{"content": [{"type": "text", "text": "a"}, {"type": "text", "text": "bc"}]},
              {"content": "d"}]  # fmt: skip
    path = write(tmp_path / "f", [
        attach("model", blocks, "user", modelId="x"),
        attach("model", {"content": "a dict"}, "assistant", modelId="x"),
        attach("model", [{"content": [{"type": "image"}]}], None, modelId="x"),
        attach("model", [{"content": [{"type": "text", "text": 5}]}], modelId="x"),
        attach("model", [{"content": ""}], modelId="x"),
        attach("model", [7], modelId="x"),
        {"type": "attachment", "attachment": {"type": "date", "date": "d"}, "renderedRole": "user"},
        attach("prompt_snapshot", "secret tools", tools=[{"name": "Read"}]),
        attach(f"x-{SESSION}", "secret"),
        {"type": f"y-{SESSION}"},
    ])  # fmt: skip
    out = transcript.read(path, own=(), secrets=["secret"])
    assert (out[0]["text"], out[0]["rendered_length"], out[0]["role"]) == ("a\nbc\nd", 6, "user")
    assert (out[1]["role"], "role" in out[2], out[6]["role"]) == ("<other>", False, "user")
    assert all("rendered_length" not in e and json.loads(e["text"]) == {"modelId": "x"}
               for e in out[1:6])  # another shape keeps the fields  # fmt: skip
    assert json.loads(out[7]["text"])["tools"] == {"names": ["Read"], "count": 1}
    assert (out[8]["kind"], out[9]["kind"]) == ("x-<id>", "entry:y-<id>")
    assert "secret" not in json.dumps(out)
