"""hifi.core.index.reader — binary index parser (v2/v3/v4).

Parses the staged entries and preserves unknown extension blocks
byte-for-byte so a read/write cycle never loses data hifi doesn't
understand yet.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

from hifi.core.index.entry import EXTENDED_FLAG, FIXED_SIZE, STAGE_MASK, STAGE_SHIFT, IndexEntry
from hifi.core.index.format import CHECKSUM_SIZE, HEADER_SIZE, IndexHeader, verify_checksum


@dataclass
class ParsedIndex:
    header: IndexHeader
    entries: list[IndexEntry] = field(default_factory=list)
    # raw extension blocks, preserved verbatim on rewrite
    extensions: list[tuple[bytes, bytes]] = field(default_factory=list)

    def find(self, name: str, stage: int = 0) -> IndexEntry | None:
        for e in self.entries:
            if e.name == name and e.stage == stage:
                return e
        return None


def read_varint(data: bytes, offset: int) -> tuple[int, int]:
    """git's offset-style varint (used by v4 prefix compression)."""
    result = 0
    shift = 0
    while True:
        byte = data[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, offset
        shift += 7


def parse(data: bytes) -> ParsedIndex:
    """Parse a full index file body (with trailing checksum)."""
    if not verify_checksum(data):
        raise ValueError("index checksum mismatch — file is corrupt")

    header = IndexHeader.parse(data)
    offset = HEADER_SIZE
    entries: list[IndexEntry] = []
    prev_name = ""
    version = header.version

    for _ in range(header.entry_count):
        entry, offset = _read_entry(data, offset, version, prev_name)
        prev_name = entry.name
        entries.append(entry)

    # optional v3 extended-flags word sits right after each v3 entry with
    # the EXTENDED bit — handled inside _read_entry. Extensions follow.

    extensions: list[tuple[bytes, bytes]] = []
    while offset < len(data) - CHECKSUM_SIZE:
        sig = data[offset:offset + 4]
        size = struct.unpack(">I", data[offset + 4:offset + 8])[0]
        payload = data[offset + 8:offset + 8 + size]
        if len(payload) != size:
            raise ValueError(f"extension {sig!r} truncated")
        extensions.append((sig, payload))
        offset += 8 + size

    return ParsedIndex(header=header, entries=entries, extensions=extensions)


def _read_entry(data: bytes, offset: int, version: int, prev_name: str) -> tuple[IndexEntry, int]:
    fixed = struct.unpack(">10I20sH", data[offset:offset + FIXED_SIZE])
    (
        ctime_sec, ctime_nsec, mtime_sec, mtime_nsec,
        dev, ino, mode, uid, gid, size,
        oid_bytes, flags,
    ) = fixed

    entry_offset = offset + FIXED_SIZE

    stage = (flags >> STAGE_SHIFT) & STAGE_MASK
    extended = bool(flags & EXTENDED_FLAG)

    # v3: one extra u16 of extended flags follows when the bit is set
    extra_flags = 0
    if version >= 3 and extended:
        extra_flags = struct.unpack(">H", data[entry_offset:entry_offset + 2])[0]
        entry_offset += 2

    if version >= 4:
        # prefix-compressed name: varint shared length + suffix
        shared, entry_offset = read_varint(data, entry_offset)
        nul = data.index(b"\x00", entry_offset)
        suffix = data[entry_offset:nul]
        name = prev_name[:shared] + suffix.decode("utf-8")
        # v4 entries are NUL-terminated, not padded
        offset_end = nul + 1
    else:
        # v2/v3: fixed name length (or scan to NUL when length field is maxed)
        name_len = flags & 0x0FFF
        if name_len == 0x0FFF:
            nul = data.index(b"\x00", entry_offset)
            name = data[entry_offset:nul].decode("utf-8")
            total = FIXED_SIZE + (nul - offset) + 1
        else:
            name = data[entry_offset:entry_offset + name_len].decode("utf-8")
            total = FIXED_SIZE + name_len + 1
        # pad entry to multiple of 8 (v2) or 4 (v3)
        align = 8 if version == 2 else 4
        if total % align:
            total += align - (total % align)
        offset_end = offset + total

    entry = IndexEntry(
        ctime_sec=ctime_sec, ctime_nsec=ctime_nsec,
        mtime_sec=mtime_sec, mtime_nsec=mtime_nsec,
        dev=dev, ino=ino, mode=mode, uid=uid, gid=gid, size=size,
        oid=oid_bytes.hex(),
        name=name,
        stage=stage,
        extended=extended,
    )
    entry.extra_flags = extra_flags  # preserved even though hifi doesn't use it
    return entry, offset_end