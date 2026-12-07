"""The capture's transcript reader (docs/t2/hosted-cli-design.md, "the capture (Y A-80)").

It finds the one `<session id>.jsonl` the capture call made, by the CLI's own folder rule, and
reads only that file. Each entry the caller did not write keeps its kind, its length, and the
role and length of the text the CLI rendered into the request; allowlisted kinds also keep that
text or their safe fields, redacted, with its SHA-256. Other kinds (`credential_org` holds an
organization id) are never parsed past their kind. Nothing here calls a model.
"""

import hashlib
import json
import re
import unicodedata
from collections.abc import Collection, Iterable, Mapping
from pathlib import Path
from typing import Any

LIMIT = 200  # the CLI hashes longer names (2.1.323); the capture refuses rather than guess
KINDS = ("date", "environment", "session_context", "model", "skill_listing",
         "deferred_tools_record", "prompt_snapshot")  # fmt: skip
EMAIL = re.compile(r"[^\s@\"'<>(),;:]{1,256}(@|%40)[^\s@\"'<>(),;:]{0,256}[^\s@\"'<>(),;:.]", re.I)
ID = re.compile(r"(?<![0-9a-f])[0-9a-f]{8}(-?[0-9a-f]{4}){3}-?[0-9a-f]{12}(?![0-9a-f])", re.I)
TEXT_KINDS = ("date", "model", "skill_listing")  # rendered text kept as is; others by fields
SHORTEST = 3  # a shorter secret is not replaced: it would match inside ordinary words
DIRS = ("workingDirectory", "scratchpadDirectory", "additionalWorkingDirectories")
SAFE_ENV = ("platform", "shell", "isWorktree", "isGitRepo")  # other keys: by key and length


class GuardError(RuntimeError):
    """The transcript is not exactly what the capture call made: nothing is read or removed."""


def encode(path: str) -> str | None:
    """The CLI's folder name for a working directory, or None when it would be hashed."""
    name = re.sub(r"[^a-zA-Z0-9]", "-", path)
    return name if len(name) <= LIMIT else None


def candidates(projects: Path, cwd: Path) -> list[Path]:
    """The folders the CLI may use: the path as made and as resolved (macOS `/private/var`)."""
    names = [encode(str(cwd)), encode(str(cwd.resolve()))]
    if None in names:
        raise GuardError("the working directory's folder name would be hashed")
    return [projects / n for n in dict.fromkeys(n for n in names if n)]


def transcript(projects: Path, folders: Iterable[Path], session: str) -> Path:
    """The call's one transcript: exactly one candidate folder exists, it is a real (not linked)
    direct child of `projects`, and it holds exactly one regular file, `<session>.jsonl`, where
    `session` is the call's own `init` session id."""
    present = [f for f in folders if f.exists() or f.is_symlink()]
    if len(present) != 1:
        raise GuardError(f"{len(present)} candidate folders present, not 1")
    (folder,) = present
    if folder.is_symlink() or folder.parent != projects or not folder.is_dir():
        raise GuardError("the folder is not a real direct child of the projects folder")
    files = list(folder.iterdir())
    if len(files) != 1 or files[0].is_symlink() or not files[0].is_file() or (
            files[0].name != f"{session}.jsonl"):  # fmt: skip
        raise GuardError("the folder does not hold exactly the call's session transcript")
    return files[0]


def redact(text: str, secrets: Iterable[str]) -> str:
    """Emails and ids first (a name inside an email must not break its pattern), then every given
    secret in any case, longest first, by placeholders numbered in a fixed order."""
    text = ID.sub("<id>", EMAIL.sub("<email>", unicodedata.normalize("NFC", text)))
    spellings = {unicodedata.normalize("NFC", s) for s in secrets if len(s) >= SHORTEST}
    spellings |= {json.dumps(s)[1:-1] for s in spellings}  # as written inside kept fields
    kept = sorted(spellings, key=lambda s: (-len(s), s))
    for n, secret in enumerate(kept):
        text = re.sub(re.escape(secret), f"<private-{n}>", text, flags=re.IGNORECASE)
    return text


def _length(value: object) -> int:
    return len(json.dumps(value, sort_keys=True, ensure_ascii=False))


def _dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _rendered(entry: Mapping[str, Any]) -> str | None:
    """The text the CLI rendered into the request: `rendered` is a list of messages, each with
    `content` either a string or a list of text blocks. Any other shape is None (fields kept)."""
    rendered = entry.get("rendered")
    contents = [_dict(m).get("content") for m in rendered] if isinstance(rendered, list) else [0]
    blocks = [b for c in contents for b in ([{"type": "text", "text": c}] if isinstance(c, str)
                                            else c if isinstance(c, list) else [0])]  # fmt: skip
    texts = [_dict(b).get("text") for b in blocks if _dict(b).get("type") == "text"]
    ok = len(texts) == len(blocks) and all(isinstance(t, str) for t in texts)
    return ("\n".join(texts) or None) if ok else None  # type: ignore[arg-type]


def _names(items: object) -> dict[str, Any]:
    """A list of tools or entries by name and count only; anything else by its type."""
    if not isinstance(items, list):
        return {"count": None, "type": type(items).__name__}
    names = [i["name"] if isinstance(i, dict) and isinstance(i.get("name"), str) else "<item>"
             for i in items]  # fmt: skip
    return {"names": names, "count": len(items)}


def _kept(kind: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """The fields of an allowlisted kind that are kept, before redaction."""
    if kind == "environment":
        snap = _dict(body.get("snapshot"))
        return {"snapshot": {k: "<dir>" if k in DIRS else v if k in SAFE_ENV and not isinstance(
            v, (dict, list)) else {"length": _length(v)} for k, v in snap.items()}}  # fmt: skip
    if kind == "session_context":
        context = _dict(body.get("context"))
        return {"context": {k: "<email>" if k == "userEmail" else {"length": _length(v)}
                            for k, v in context.items()}}  # fmt: skip
    if kind == "prompt_snapshot":
        return {"systemPrompt": body.get("systemPrompt"), "cliPrefix": body.get("cliPrefix"),
                "tools": _names(body.get("tools"))}  # fmt: skip
    if kind == "skill_listing":
        return {k: body.get(k) for k in ("content", "names", "skillCount")}
    if kind == "deferred_tools_record":
        return {"entries": _names(body.get("entries")),
                "toolInputCopies": _names(body.get("toolInputCopies"))["count"]}  # fmt: skip
    return {k: v for k, v in body.items() if k != "type"}


def _text(kind: str, entry: Mapping[str, Any], body: Mapping[str, Any]) -> str:
    """What is kept of an allowlisted kind, before redaction: the rendered text for TEXT_KINDS,
    else the safe fields (fail closed: `userEmail`, for one, is a whole sentence)."""
    rendered = _rendered(entry)
    if rendered is not None and kind in TEXT_KINDS:
        return rendered
    return json.dumps(_kept(kind, body), sort_keys=True, ensure_ascii=False)


def read(path: Path, own: Collection[str], secrets: Iterable[str]) -> list[dict[str, Any]]:
    """Each attachment, and each entry whose type is not in `own` (the caller's message and the
    reply) or that the CLI marks as its own (`isMeta`), in order: kind, length (of the message,
    where there is one), the role and length of its rendered text, and for an allowlisted kind
    its redacted text and SHA-256. A last item counts the entries of `own` types."""
    keep = list(secrets)
    out: list[dict[str, Any]] = []
    owned = [0, 0]
    for line in path.read_text(encoding="utf-8").split("\n"):  # not splitlines: JSON keeps U+2028
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            out.append({"kind": "unparsed line", "length": len(line)})
            continue
        if not isinstance(entry, dict):
            continue
        body = entry.get("attachment")
        if entry.get("type") == "attachment" and isinstance(body, dict):
            kind = body["type"] if isinstance(body.get("type"), str) else "<no kind>"
            item: dict[str, Any] = {"kind": redact(kind, keep), "length": _length(body)}
            role, rendered = entry.get("renderedRole"), _rendered(entry)
            if role is not None:
                item["role"] = role if role in ("system", "user") else "<other>"
            if rendered is not None:
                item["rendered_length"] = len(rendered)
            if kind in KINDS:
                text = redact(_text(kind, entry, body), keep)
                item |= {"text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()}
            out.append(item)
        elif entry.get("type") not in own or entry.get("isMeta") is True:  # the CLI's text
            meta = "-meta" if entry.get("isMeta") is True else ""
            kind = entry["type"] if isinstance(entry.get("type"), str) else "<no type>"
            out.append({"kind": redact(f"entry:{kind}{meta}", keep),
                        "length": _length(entry.get("message", entry))})  # fmt: skip
        else:
            owned[0] += 1
            owned[1] += _length(entry.get("message", entry))
    return [*out, {"kind": "own entries", "count": owned[0], "length": owned[1]}]


def scrub(entries: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    """Jeff's choice before commit: the entries of `kind` keep their kind and lengths only."""
    lengths = ("kind", "length", "role", "rendered_length", "count")
    return [{**{k: e[k] for k in lengths if k in e}, "scrubbed_by_jeff": True}
            if e["kind"] == kind else e for e in entries]  # fmt: skip
