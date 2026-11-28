"""minigit.objects — Phase 1 target: read/write Git loose objects.

Implements the format verified by experiments/e02:
    raw = zlib(header + NUL + payload), where header = "<type> <size>"
    object_id = sha1(header + NUL + payload)

For now this is a stub module that decodes loose objects (same logic as e02,
promoted into the library). Phase 1 will add encode/write for all four types
and interop tests against real git.
"""

from __future__ import annotations

import hashlib
import zlib
from pathlib import Path

NUL = b"\x00"
VALID_TYPES = ("blob", "tree", "commit", "tag")


def object_path(git_dir: Path, oid: str) -> Path:
    """Where a loose object with id `oid` lives, e.g. .git/objects/ab/cdef..."""
    return git_dir / "objects" / oid[:2] / oid[2:]


def decode_loose(path: Path) -> tuple[str, bytes]:
    """Read a loose object file; return (type, payload)."""
    raw = zlib.decompress(path.read_bytes())
    nul = raw.index(NUL)
    header, payload = raw[:nul], raw[nul + 1 :]
    obj_type, size_str = header.decode().split()
    size = int(size_str)
    if len(payload) != size:
        raise ValueError(f"size mismatch: header says {size}, payload is {len(payload)}")
    if obj_type not in VALID_TYPES:
        raise ValueError(f"unknown object type: {obj_type}")
    return obj_type, payload


def oid_of(obj_type: str, payload: bytes) -> str:
    """Compute the SHA-1 object id for a given type/payload."""
    return hashlib.sha1(f"{obj_type} {len(payload)}".encode() + NUL + payload).hexdigest()


def read_object(git_dir: Path, oid: str) -> tuple[str, bytes]:
    """Read a loose object by id; returns (type, payload)."""
    return decode_loose(object_path(git_dir, oid))


# Phase 1 TODO (see docs plan):
#   write_object(git_dir, type, payload) -> oid   (loose write, 442 perms)
#   parse_tree(payload) / build_tree(entries)
#   parse_commit(payload) / build_commit(fields)