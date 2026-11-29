"""hifi.core.index.format — header, versions, checksums.

The index file starts with:
    "DIRC" <u32 version> <u32 entry-count>
Supported versions: 2, 3, 4. The file ends with a SHA-1 over everything
before it; a mismatch means corruption and hifi refuses the file.
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass

MAGIC = b"DIRC"
SUPPORTED_VERSIONS = (2, 3, 4)
CHECKSUM_SIZE = 20

HEADER_SIZE = 12  # magic + version + count


@dataclass(frozen=True)
class IndexHeader:
    version: int
    entry_count: int

    def serialize(self) -> bytes:
        if self.version not in SUPPORTED_VERSIONS:
            raise ValueError(f"unsupported index version: {self.version}")
        return MAGIC + struct.pack(">II", self.version, self.entry_count)

    @classmethod
    def parse(cls, data: bytes) -> "IndexHeader":
        if len(data) < HEADER_SIZE:
            raise ValueError("index file too short for a header")
        if data[:4] != MAGIC:
            raise ValueError(f"bad index magic: {data[:4]!r}")
        version, count = struct.unpack(">II", data[4:HEADER_SIZE])
        if version not in SUPPORTED_VERSIONS:
            raise ValueError(f"unsupported index version: {version}")
        return cls(version=version, entry_count=count)


def checksum(data: bytes) -> bytes:
    """Trailing checksum: SHA-1 over all preceding bytes."""
    return hashlib.sha1(data).digest()


def verify_checksum(data: bytes) -> bool:
    """True when the final 20 bytes match the SHA-1 of the rest."""
    if len(data) < CHECKSUM_SIZE:
        return False
    return checksum(data[:-CHECKSUM_SIZE]) == data[-CHECKSUM_SIZE:]