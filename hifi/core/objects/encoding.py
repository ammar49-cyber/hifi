"""hifi.core.objects.encoding — loose object encode/decode.

Reproduces: the loose object file format, verified by experiments/e02:

    file bytes = zlib( "<type> <size>" NUL payload )
    object id  = sha1( "<type> <size>" NUL payload )

Decoding validates header, type, and size — a corrupt object must raise,
never silently pass (AGENTS.md rule).
"""

from __future__ import annotations

from dataclasses import dataclass

from hifi.core.objects.types import ObjectType
from hifi.core.zlibcodec import deflate, inflate

NUL = b"\x00"


@dataclass(frozen=True)
class LooseObject:
    """A decoded loose object: its type and raw payload bytes."""

    type: ObjectType
    payload: bytes

    def __post_init__(self) -> None:
        if self.payload is None:
            raise ValueError("payload must be bytes")


def encode_loose(obj_type: ObjectType, payload: bytes) -> bytes:
    """Produce the exact bytes written to .git/objects/xx/yyyy..."""
    header = f"{obj_type.to_header()} {len(payload)}".encode()
    return deflate(header + NUL + payload)


def decode_loose(file_bytes: bytes) -> LooseObject:
    """Parse the bytes of a loose object file into type + payload."""
    raw = inflate(file_bytes)

    nul = raw.find(NUL)
    if nul == -1:
        raise ValueError(f"loose object header has no NUL terminator: {raw[:32]!r}")

    header = raw[:nul].decode("ascii", errors="strict")
    try:
        type_name, size_str = header.split(" ", 1)
    except ValueError:
        raise ValueError(f"malformed loose header: {header!r}") from None

    obj_type = ObjectType.from_header(type_name)

    try:
        size = int(size_str)
    except ValueError:
        raise ValueError(f"non-numeric size in loose header: {size_str!r}") from None

    payload = raw[nul + 1 :]
    if len(payload) != size:
        raise ValueError(f"size mismatch: header says {size}, payload is {len(payload)}")

    return LooseObject(type=obj_type, payload=payload)