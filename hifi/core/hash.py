"""hifi.core.hash — object id computation.

Reproduces: the way Git computes object ids. An object id is the hex digest of
the *stored* bytes: "<type> <size>" + NUL + payload, hashed with SHA-1
(or SHA-256 in repos initialized with objectFormat=sha256).
"""

from __future__ import annotations

import hashlib
from typing import Callable

NUL = b"\x00"

# SHA-1 produces 20-byte / 40-hex ids; SHA-256 produces 32-byte / 64-hex ids.
HEX_LENGTHS = {"sha1": 40, "sha256": 64}
RAW_LENGTHS = {"sha1": 20, "sha256": 32}


def _algo(name: str) -> Callable:
    try:
        return getattr(hashlib, name)
    except AttributeError as exc:  # pragma: no cover - depends on build
        raise ValueError(f"unsupported hash algorithm: {name!r}") from exc


def stored_form(obj_type: str, payload: bytes) -> bytes:
    """The exact bytes that get hashed and deflated: header + NUL + payload."""
    if obj_type not in ("blob", "tree", "commit", "tag"):
        raise ValueError(f"not an object type: {obj_type!r}")
    return f"{obj_type} {len(payload)}".encode() + NUL + payload


def compute_id(obj_type: str, payload: bytes, algo: str = "sha1") -> str:
    """Object id for a given type/payload, e.g. blob + b'hello' -> 40 hex chars."""
    return _algo(algo)(stored_form(obj_type, payload)).hexdigest()


def compute_raw_id(obj_type: str, payload: bytes, algo: str = "sha1") -> bytes:
    """Binary (non-hex) object id, as embedded in tree entries and packfiles."""
    return _algo(algo)(stored_form(obj_type, payload)).digest()


def is_valid_hex_oid(oid: str, algo: str = "sha1") -> bool:
    """True if oid looks like a valid object id for the algorithm."""
    return (
        len(oid) == HEX_LENGTHS[algo]
        and all(c in "0123456789abcdef" for c in oid)
    )


def abbreviate(oid: str, length: int = 7) -> str:
    """Short (unambiguous-check pending) form of an object id."""
    if not (4 <= length <= len(oid)):
        raise ValueError("abbreviation length must be between 4 and full id length")
    return oid[:length]