"""hifi.core.zlibcodec — compression of stored objects.

Reproduces: loose object files are zlib-deflated (RFC 1950/1951), default
compression level 1 in git's loose writer. hifi decodes any valid zlib stream
and encodes at level 1 to stay byte-compatible with git where it matters
(note: zlib output bytes are not required to match — git reads any valid stream).
"""

from __future__ import annotations

import zlib

# git writes loose objects with compressLevel=1 (fast, good enough for storage)
WRITE_LEVEL = 1


def deflate(data: bytes, level: int = WRITE_LEVEL) -> bytes:
    """Compress bytes into a zlib stream, the way git stores loose objects."""
    return zlib.compress(data, level)


def inflate(data: bytes) -> bytes:
    """Decompress a zlib stream produced by git or hifi.

    Fails loudly on malformed input — never silently guess (AGENTS.md rule).
    """
    try:
        return zlib.decompress(data)
    except zlib.error as exc:
        head = data[:32].hex()
        raise ValueError(f"malformed zlib stream (first bytes: {head}): {exc}") from exc