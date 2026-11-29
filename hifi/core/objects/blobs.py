"""hifi.core.objects.blobs — blob objects.

Reproduces: git's simplest object. A blob is *just* file bytes — no filename,
no mtime, no permissions. Two files with identical content share one blob
(content-addressing at work).
"""

from __future__ import annotations

from dataclasses import dataclass

from hifi.core.objects.types import ObjectType


@dataclass(frozen=True)
class Blob:
    """A file's content, stored verbatim."""

    data: bytes

    @property
    def type(self) -> ObjectType:
        return ObjectType.BLOB

    def payload(self) -> bytes:
        """Raw bytes that get hashed/stored under the blob's id."""
        return self.data

    @classmethod
    def from_bytes(cls, data: bytes) -> "Blob":
        return cls(data=data)

    @classmethod
    def from_file(cls, path) -> "Blob":
        """Read a worktree file's bytes into a blob (git hash-object path)."""
        from pathlib import Path
        return cls(data=Path(path).read_bytes())