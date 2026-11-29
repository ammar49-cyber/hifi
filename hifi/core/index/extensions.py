"""hifi.core.index.extensions — extension blocks after the entries.

Known signatures (TREE, REUC, UNTR, FSMN, EOIE) are parsed just enough to
be identified; payloads of unknown or unreimplemented blocks are kept
byte-for-byte and re-emitted on save. Losing data we don't understand yet
would be a format violation.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

# recognized signatures
TREE = b"TREE"
REUC = b"REUC"
UNTR = b"UNTR"
FSMN = b"FSMN"
EOIE = b"EOIE"

KNOWN = (TREE, REUC, UNTR, FSMN, EOIE)


@dataclass(frozen=True)
class ExtensionBlock:
    sig: bytes
    payload: bytes

    @property
    def is_known(self) -> bool:
        return self.sig in KNOWN

    def serialize(self) -> bytes:
        return self.sig + struct.pack(">I", len(self.payload)) + self.payload


def parse_blocks(data: bytes, offset: int, end: int) -> "list[ExtensionBlock]":
    """Parse trailing blocks between the last entry and the checksum."""
    blocks: list[ExtensionBlock] = []
    while offset + 8 <= end:
        sig = data[offset:offset + 4]
        size = struct.unpack(">I", data[offset + 4:offset + 8])[0]
        payload = data[offset + 8:offset + 8 + size]
        if len(payload) != size:
            raise ValueError(f"extension {sig!r} claims {size} bytes, file truncated")
        blocks.append(ExtensionBlock(sig=sig, payload=payload))
        offset += 8 + size
    return blocks


def find(blocks: "list[ExtensionBlock]", sig: bytes) -> ExtensionBlock | None:
    for b in blocks:
        if b.sig == sig:
            return b
    return None