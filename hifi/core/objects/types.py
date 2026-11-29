"""hifi.core.objects.types — the four object types.

Reproduces: git's object type vocabulary. Exactly four types exist; anything
else on disk is corruption, and hifi must reject it loudly.
"""

from __future__ import annotations

from enum import Enum


class ObjectType(str, Enum):
    """The closed set of git object types."""

    BLOB = "blob"
    TREE = "tree"
    COMMIT = "commit"
    TAG = "tag"

    @classmethod
    def from_header(cls, name: str) -> "ObjectType":
        """Parse the type name found in a loose object header; strict."""
        try:
            return cls(name)
        except ValueError:
            raise ValueError(f"unknown object type in header: {name!r}") from None

    def to_header(self) -> str:
        return self.value

    @property
    def is_fully_parsed(self) -> bool:
        """True when payload has internal structure (tree/commit/tag)."""
        return self is not ObjectType.BLOB