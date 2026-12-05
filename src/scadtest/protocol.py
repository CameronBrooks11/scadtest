"""Decoding of scadtest/1 records (docs/spec.md §6)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

PREFIX = "scadtest/1"
KINDS = frozenset({"case", "enter", "check", "geom", "decl", "end"})

# A decoded OpenSCAD value: None (undef), bool, float, str, list of values, or Unsupported.
Value = object


class ProtocolError(ValueError):
    """A record that carries this run's nonce but does not parse."""


@dataclass(frozen=True)
class Unsupported:
    """A value of a type the protocol names but does not carry (function, range, object)."""

    type: str

    def __str__(self) -> str:
        return f"<{self.type}>"


@dataclass(frozen=True)
class Record:
    kind: str
    fields: tuple[Value, ...]


_SAFE = re.compile(r"[A-Za-z0-9._-]")
_TOKEN = re.compile(r"[nsx]:[A-Za-z0-9._~;-]*")
_NUM = re.compile(r"(-?)(\d+)p(-?\d+)")


def decode_text(s: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(s):
        if s[i] == "~":
            j = s.find(";", i)
            if j < 0 or not re.fullmatch(r"[0-9a-f]{1,6}", s[i + 1 : j]):
                raise ProtocolError(f"bad escape at {i} in {s!r}")
            cp = int(s[i + 1 : j], 16)
            if cp > 0x10FFFF:
                raise ProtocolError(f"code point out of range in {s!r}")
            out.append(chr(cp))
            i = j + 1
        elif _SAFE.fullmatch(s[i]):
            out.append(s[i])
            i += 1
        else:
            raise ProtocolError(f"unescaped {s[i]!r} in {s!r}")
    return "".join(out)


def decode_number(s: str) -> float:
    if s in ("inf", "-inf", "nan"):
        return float(s)
    if s == "-0":
        return -0.0
    m = _NUM.fullmatch(s)
    if not m:
        raise ProtocolError(f"bad number {s!r}")
    mantissa, exponent = int(m.group(2)), int(m.group(3))
    if mantissa >= 2**53:
        raise ProtocolError(f"mantissa out of range in {s!r}")
    try:
        value = math.ldexp(float(mantissa), exponent)
    except OverflowError:
        raise ProtocolError(f"number out of range {s!r}") from None
    return -value if m.group(1) else value


def _value(s: str, i: int) -> tuple[Value, int]:
    if i >= len(s):
        raise ProtocolError(f"value expected at end of {s!r}")
    c = s[i]
    if c == "u":
        return None, i + 1
    if c in "tf":
        return c == "t", i + 1
    if c == "[":
        items: list[Value] = []
        i += 1
        if i < len(s) and s[i] == "]":
            return items, i + 1
        while True:
            item, i = _value(s, i)
            items.append(item)
            if i < len(s) and s[i] == "]":
                return items, i + 1
            if i >= len(s) or s[i] != ",":
                raise ProtocolError(f"',' or ']' expected at {i} in {s!r}")
            i += 1
    m = _TOKEN.match(s, i)
    if not m:
        raise ProtocolError(f"bad value at {i} in {s!r}")
    body = m.group(0)[2:]
    if c == "n":
        return decode_number(body), m.end()
    if c == "s":
        return decode_text(body), m.end()
    return Unsupported(decode_text(body)), m.end()


def decode_value(s: str) -> Value:
    value, end = _value(s, 0)
    if end != len(s):
        raise ProtocolError(f"trailing data in {s!r}")
    return value


def parse(echo_text: str, nonce: str) -> Record | None:
    """Parse the text of one ECHO message.

    Returns None for user output, a Record for one of this run's records, and raises
    ProtocolError for a record that has another nonce or does not parse.
    """
    if not (echo_text.startswith(f'"{PREFIX} ') and echo_text.endswith('"')):
        return None
    parts = echo_text[1:-1].split(" ")
    if len(parts) < 3:
        raise ProtocolError(f"truncated record {echo_text!r}")
    if parts[1] != nonce:
        raise ProtocolError(f"record with another nonce: {echo_text!r}")
    if parts[2] not in KINDS:
        raise ProtocolError(f"unknown record kind {parts[2]!r}")
    return Record(parts[2], tuple(decode_value(p) for p in parts[3:]))
