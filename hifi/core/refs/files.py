"""hifi.core.refs.files — loose ref files.

Reproduces: loose ref storage. A branch is literally a one-line file
containing `<oid>\\n`. Updates are atomic (temp + rename), and writes go to
loose files even when a packed-refs entry exists — loose always shadows packed.
"""

from __future__ import annotations

from pathlib import Path

from hifi.core.fs import atomic_write
from hifi.core.refs.names import RefName
from hifi.core.hash import is_valid_hex_oid

_NL = "\n"


class LooseRefFile:
    """Read/write access to one loose ref file."""

    def __init__(self, git_dir: Path, ref: RefName) -> None:
        self.git_dir = Path(git_dir)
        self.ref = ref
        self.path = git_dir / ref.relpath

    # ---------- reads ----------

    def exists(self) -> bool:
        return self.path.is_file()

    def read_oid(self) -> str | None:
        """The oid this ref points to, or None if the loose file is absent."""
        if not self.path.is_file():
            return None
        text = self.path.read_text()
        oid = text.strip()
        if not is_valid_hex_oid(oid):
            raise ValueError(f"corrupt ref file {self.path}: {oid!r}")
        return oid

    # ---------- writes ----------

    def write_oid(self, oid: str) -> None:
        """Point this ref at oid; creates parent dirs, atomic replace."""
        if not is_valid_hex_oid(oid):
            raise ValueError(f"not an object id: {oid!r}")
        atomic_write(self.path, (oid + _NL).encode())

    def delete(self) -> bool:
        """Remove the loose ref (packed copy, if any, remains until gc).
        Returns True if a loose file was removed."""
        if self.path.is_file():
            self.path.unlink()
            self._prune_empty_parents()
            return True
        return False

    def _prune_empty_parents(self) -> None:
        """git prunes empty ref directories after branch deletion; so do we."""
        parent = self.path.parent
        stop = self.git_dir / "refs"
        while parent != stop and parent != self.git_dir:
            try:
                parent.rmdir()  # only succeeds when empty
            except OSError:
                return
            parent = parent.parent


def list_loose_refs(git_dir: Path, prefix: str = "refs/") -> "list[RefName]":
    """All loose refs under a prefix, sorted by name — like git for-each-ref."""
    git_dir = Path(git_dir)
    root = git_dir / prefix
    refs: list[RefName] = []
    if not root.is_dir():
        return refs
    for f in sorted(root.rglob("*")):
        if f.is_file() and not f.name.endswith(".lock"):
            rel = f.relative_to(git_dir)
            refs.append(RefName(str(rel)))
    return refs