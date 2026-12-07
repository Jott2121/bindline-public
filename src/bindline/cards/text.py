"""One line of output from user text: control characters escaped, long text cut.

Every refusal and INVALID line in the gate and the card kit passes user text (a key, a header
cell, a value, a file name) through `one_line`, so one bad field can neither forge a second
output line (#238 m-3) nor flood the output (#236 m-5).
"""

import re

# line breaks (C0, DEL, C1, U+2028, U+2029) and format characters that hide or reorder text
# (bidi controls, zero-width characters, the BOM) (#239 m-5)
UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")


def one_line(text: str, limit: int) -> str:
    """`text` with each control character or line separator shown escaped, as `repr` shows it,
    then cut to `limit` characters with "..." when longer."""
    safe = UNSAFE.sub(lambda m: repr(m.group())[1:-1], text)
    return safe if len(safe) <= limit else safe[:limit] + "..."


def say(text: str, limit: int = 2000) -> str:
    """One output line: `text` through `one_line`, then the newline. For a line built from file
    names, keys or messages a user controls (#239 B-1, m-6, m-7)."""
    return one_line(text, limit) + "\n"
