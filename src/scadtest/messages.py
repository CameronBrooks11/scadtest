"""Classification of OpenSCAD's message stream (research/01 §2).

Each message starts with a known prefix at the start of a line. A line without one
continues the previous message: OpenSCAD prints strings raw, so a newline inside an
echoed string splits it across lines.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Prefix -> kind. Kinds: echo, warning, error, trace, other.
_PREFIXES = {
    "ECHO": "echo",
    "WARNING": "warning",
    "DEPRECATED": "warning",
    "FONT-WARNING": "warning",
    "EXPORT-WARNING": "warning",
    "ERROR": "error",
    "EXPORT-ERROR": "error",
    "PARSER-ERROR": "error",
    "TRACE": "trace",
}
_LINE = re.compile(r"(" + "|".join(re.escape(p) for p in _PREFIXES) + r"): ?(.*)", re.S)


@dataclass
class Message:
    kind: str  # echo | warning | error | trace | other
    prefix: str  # "ECHO", ..., or "" for a message with no prefix
    text: str  # without the prefix; continuation lines joined with "\n"

    def line(self) -> str:
        return f"{self.prefix}: {self.text}" if self.prefix else self.text


def classify(output: str) -> list[Message]:
    messages: list[Message] = []
    for raw in output.splitlines():
        m = _LINE.fullmatch(raw)
        if m:
            messages.append(Message(_PREFIXES[m.group(1)], m.group(1), m.group(2)))
        elif messages:
            messages[-1].text += "\n" + raw
        elif raw.strip():
            # Output before any prefixed message, such as "Can't parse file": reported as is,
            # and treated as an error by the verdict.
            messages.append(Message("other", "", raw))
    return messages


_ASSERT = re.compile(
    r"Assertion '.*?' failed(?:: (.*?))?(?: (?:in file .*, line|on line) \d+)?", re.S
)


def assertion_message(error_text: str) -> str | None:
    """The user's message from a failed-assert ERROR, or None if it is another error.

    OpenSCAD prints `Assertion '<expr>' failed: "<message>" in file <f>, line <n>`; the
    message is quoted but not escaped. A failed assert with no message returns "".
    """
    m = _ASSERT.fullmatch(error_text)
    if not m:
        return None
    msg = m.group(1) or ""
    if len(msg) >= 2 and msg[0] == '"' and msg[-1] == '"':
        msg = msg[1:-1]
    return msg
