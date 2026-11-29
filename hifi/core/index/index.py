"""hifi.core.index.index — the Index facade.

Loads, queries, mutates, and saves the staging area. All file access is
atomic; load raises on checksum mismatch rather than trusting a corrupt
file.
"""

from __future__ import annotations

from pathlib import Path

from hifi.core.fs import atomic_write
from hifi.core.index import reader, writer
from hifi.core.index.entry import IndexEntry
from hifi.core.index.reader import ParsedIndex
from hifi.core.index.extensions import ExtensionBlock, parse_blocks, find


class Index:
    """The staging area of one repository."""

    def __init__(self, git_dir: Path) -> None:
        self.git_dir = Path(git_dir)
        self.path = git_dir / "index"
        self._parsed: ParsedIndex | None = None

    # ---------- load / save ----------

    def load(self) -> ParsedIndex:
        if not self.path.is_file():
            self._parsed = ParsedIndex(
                header=__import__("hifi.core.index.format", fromlist=["IndexHeader"]).IndexHeader(
                    version=2, entry_count=0
                )
            )
            return self._parsed
        self._parsed = reader.parse(self.path.read_bytes())
        return self._parsed

    def save(self, version: int = 2) -> None:
        if self._parsed is None:
            raise RuntimeError("nothing loaded to save")
        atomic_write(self.path, writer.write(self._parsed, version=version))

    @property
    def entries(self) -> "list[IndexEntry]":
        if self._parsed is None:
            raise RuntimeError("index not loaded")
        return self._parsed.entries

    # ---------- staging operations ----------

    def add(self, entry: IndexEntry) -> None:
        """Insert or replace an entry (same name+stage)."""
        if self._parsed is None:
            raise RuntimeError("index not loaded")
        kept = [
            e for e in self._parsed.entries
            if not (e.name == entry.name and e.stage == entry.stage)
        ]
        kept.append(entry)
        self._parsed.entries = kept

    def remove(self, name: str, stage: int | None = None) -> bool:
        """Drop entries for a path (optionally one stage). Returns True if any went."""
        if self._parsed is None:
            raise RuntimeError("index not loaded")
        before = len(self._parsed.entries)
        self._parsed.entries = [
            e for e in self._parsed.entries
            if not (e.name == name and (stage is None or e.stage == stage))
        ]
        return len(self._parsed.entries) < before

    def get(self, name: str, stage: int = 0) -> IndexEntry | None:
        for e in self.entries:
            if e.name == name and e.stage == stage:
                return e
        return None

    def has(self, name: str) -> bool:
        return self.get(name) is not None

    # ---------- extensions ----------

    def extensions(self) -> "list[ExtensionBlock]":
        if self._parsed is None:
            raise RuntimeError("index not loaded")
        return [
            ExtensionBlock(sig=sig, payload=payload)
            for sig, payload in self._parsed.extensions
        ]

    def extension(self, sig: bytes) -> ExtensionBlock | None:
        return find(self.extensions(), sig)