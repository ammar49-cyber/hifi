"""hifi.core.refs.packed — packed-refs (read side).

Reproduces: the .git/packed-refs file written by git gc / git pack-refs:

    # pack-refs with: peeled fully-peeled <oid>
    <oid> refs/heads/main
    <oid> refs/tags/v1.0
    ^<peeled-oid>            <- annotation tag's target, one level deeper

Loose refs shadow packed entries. Writes never touch the packed file —
they always create/update the loose file instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hifi.core.refs.names import RefName
from hifi.core.hash import is_valid_hex_oid

PACKED_REFS_PATH = "packed-refs"


@dataclass(frozen=True)
class PackedEntry:
    """One packed ref line: full name -> oid (and optional peeled oid)."""

    ref: RefName
    oid: str
    peeled: str | None = None


class PackedRefs:
    """Read access to .git/packed-refs; treated as an immutable snapshot."""

    def __init__(self, git_dir: Path) -> None:
        self.git_dir = Path(git_dir)
        self.path = git_dir / PACKED_REFS_PATH
        self._entries: dict[str, PackedEntry] = {}
        self._loaded = False
        self.header: str | None = None

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self.path.is_file():
            return

        last: PackedEntry | None = None
        for line in self.path.read_text().splitlines():
            if not line or line.startswith("#"):
                if line.startswith("# pack-refs with:"):
                    self.header = line
                continue
            if line.startswith("^"):
                # peeled line attaches to the previous entry
                if last is None:
                    raise ValueError(f"packed-refs peel line before any ref: {line!r}")
                peeled = line[1:]
                if not is_valid_hex_oid(peeled):
                    raise ValueError(f"bad peeled oid in packed-refs: {peeled!r}")
                last = PackedEntry(ref=last.ref, oid=last.oid, peeled=peeled)
                self._entries[last.ref.full] = last
                continue
            oid, _, name = line.partition(" ")
            if not name:
                raise ValueError(f"malformed packed-refs line: {line!r}")
            if not is_valid_hex_oid(oid):
                raise ValueError(f"bad oid in packed-refs: {oid!r}")
            entry = PackedEntry(ref=RefName(name), oid=oid)
            self._entries[entry.ref.full] = entry
            last = entry

    def exists(self) -> bool:
        self._load()
        return bool(self._entries)

    def get(self, full_name: str) -> PackedEntry | None:
        self._load()
        return self._entries.get(full_name)

    def all(self) -> "list[PackedEntry]":
        self._load()
        return [self._entries[k] for k in sorted(self._entries)]

    def refresh(self) -> None:
        """Re-read from disk (called after gc in a long-lived process)."""
        self._loaded = False
        self._entries.clear()
        self._load()