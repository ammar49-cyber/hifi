"""hifi.core.objects.trees — tree objects.

Reproduces: git's binary tree format (see docs/phase-1-objects.md):

    entry = "<octal-mode> " <name> NUL <20-byte oid>
    modes: 100644 file, 100755 exec, 120000 symlink, 160000 gitlink,
           040000 directory — written WITHOUT the leading zero ("40000")

Gotchas encoded here:
  - dirs serialize as "40000" but git's porcelain prints "040000"
  - entries are sorted: dirs sort as if they had a trailing "/"
  - names must not contain NUL or "/"
"""

from __future__ import annotations

import os
import stat as statmod
from dataclasses import dataclass

from hifi.core.objects.types import ObjectType

NUL = b"\x00"

# canonical numeric modes as (git-mode-string, sort-adjustment)
FILE_MODE = "100644"
EXEC_MODE = "100755"
SYMLINK_MODE = "120000"
GITLINK_MODE = "160000"
DIR_MODE = "40000"  # NOTE: on-disk form has no leading zero


@dataclass(frozen=True)
class TreeEntry:
    """One child reference inside a tree: mode, name, and object id."""

    mode: str  # canonical on-disk form, e.g. "100644", "40000"
    name: str
    oid: str  # 40-hex (SHA-1)

    @property
    def is_dir(self) -> bool:
        return self.mode == DIR_MODE

    def sort_key(self) -> tuple[bytes, str]:
        """Git's tree sort order: directories sort as 'name/'."""
        name = self.name.encode() + (b"/" if self.is_dir else b"")
        return (name, self.mode)

    def serialize(self) -> bytes:
        if "\x00" in self.name or "/" in self.name:
            raise ValueError(f"invalid tree entry name: {self.name!r}")
        return (
            self.mode.encode() + b" " + self.name.encode() + NUL
            + bytes.fromhex(self.oid)
        )

    @classmethod
    def deserialize(cls, raw: bytes, offset: int) -> tuple["TreeEntry", int]:
        """Parse one entry starting at offset; return (entry, next_offset)."""
        space = raw.index(b" ", offset)
        mode = raw[offset:space].decode("ascii")

        nul = raw.index(NUL, space)
        name = raw[space + 1 : nul].decode("utf-8")

        oid_end = nul + 1 + 20
        oid = raw[nul + 1 : oid_end].hex()
        if len(raw) < oid_end:
            raise ValueError(f"tree entry {name!r} has a truncated oid")

        # accept both "40000" and "040000" when parsing (lenient read,
        # canonical write) — matches git's own parser tolerance
        if mode == "040000":
            mode = DIR_MODE
        return cls(mode=mode, name=name, oid=oid), oid_end


def mode_from_stat(st: os.stat_result) -> str:
    """Map an OS stat result to a canonical git tree mode."""
    if statmod.S_ISLNK(st.st_mode):
        return SYMLINK_MODE
    if statmod.S_ISDIR(st.st_mode):
        return DIR_MODE
    if st.st_mode & 0o111:  # any execute bit
        return EXEC_MODE
    return FILE_MODE


@dataclass(frozen=True)
class Tree:
    """An ordered list of tree entries — a directory snapshot."""

    entries: tuple[TreeEntry, ...]

    @property
    def type(self) -> ObjectType:
        return ObjectType.TREE

    def payload(self) -> bytes:
        """Serialize entries in git's canonical sort order."""
        ordered = sorted(self.entries, key=lambda e: e.sort_key())
        seen = set()
        out = bytearray()
        for entry in ordered:
            if entry.name in seen:
                raise ValueError(f"duplicate tree entry name: {entry.name!r}")
            seen.add(entry.name)
            out += entry.serialize()
        return bytes(out)

    @classmethod
    def parse(cls, payload: bytes) -> "Tree":
        entries: list[TreeEntry] = []
        offset = 0
        while offset < len(payload):
            entry, offset = TreeEntry.deserialize(payload, offset)
            entries.append(entry)
        return cls(entries=tuple(entries))

    @classmethod
    def empty(cls) -> "Tree":
        return cls(entries=())