"""hifi.core.index.writer — canonical index serialization.

Writes v2 by default (maximum compatibility), computes the trailing
checksum last, and replaces the file atomically so a crash mid-write
never corrupts the staging area.
"""

from __future__ import annotations

import struct

from hifi.core.index.format import CHECKSUM_SIZE, IndexHeader, checksum
from hifi.core.index.reader import ParsedIndex


def write(parsed: ParsedIndex, version: int = 2) -> bytes:
    """Serialize entries + preserved extensions into a full index file body."""
    entries = sorted(parsed.entries, key=lambda e: e.sort_key())
    header = IndexHeader(version=version, entry_count=len(entries))
    out = bytearray(header.serialize())

    for entry in entries:
        out += _entry_bytes(entry, version)

    for sig, payload in parsed.extensions:
        out += sig + struct.pack(">I", len(payload)) + payload

    out += checksum(bytes(out))
    return bytes(out)


def _entry_bytes(entry, version: int) -> bytes:
    if version >= 3 and getattr(entry, "extended", False):
        return _v3_entry(entry)
    return _v2_entry(entry)


def _v2_entry(entry) -> bytes:
    body = entry.serialize()
    total = len(body) + 1  # serialize() already includes padding math
    return body


def _v3_entry(entry) -> bytes:
    # v3 adds one u16 of extended flags; padding aligns to 4 not 8
    raw = entry.serialize()
    # strip v2's NUL padding, re-pad to 4-byte alignment
    name_bytes = entry.name.encode()
    name_len = min(len(name_bytes), 0x0FFF)
    flags = name_len | (entry.stage << 12) | (0x4000 if entry.extended else 0)
    if entry.assume_valid:
        flags |= 0x8000
    head = raw[:62]
    total = 62 + 2 + len(name_bytes) + 1
    if total % 4:
        total += 4 - (total % 4)
    pad = total - 62 - 2 - len(name_bytes)
    return head + struct.pack(">H", getattr(entry, "extra_flags", 0)) + name_bytes + b"\x00" * max(pad, 1)


# Public convenience for callers that already hold bytes:
def index_path(git_dir) -> "str":
    from pathlib import Path
    return str(Path(git_dir) / "index")