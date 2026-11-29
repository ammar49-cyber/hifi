"""hifi.core.index.statcache — stat signature comparison.

The whole point of the index: deciding 'unchanged' from stat data alone,
so the worktree doesn't need re-hashing on every status run. hifi's rule
follows the classic racy-timestamp discipline:

- size differs -> changed (no hash needed)
- mtime+size match -> probably unchanged (hash only if 'racy' — same
  second as the index write)
- anything else -> re-hash

Racy-git mitigation: entries whose mtime equals or post-dates the index
file's own mtime are always re-hashed, closing the classic race window.
"""

from __future__ import annotations

import os
from pathlib import Path

from hifi.core.index.entry import IndexEntry


def stat_of(path: Path):
    try:
        return path.stat()
    except FileNotFoundError:
        return None


def classify(entry: IndexEntry, path: Path, index_mtime: int) -> str:
    """'unchanged', 'changed', or 'missing' for one staged file."""
    st = stat_of(path)
    if st is None:
        return "missing"
    if st.st_size != entry.size:
        return "changed"
    if int(st.st_mtime) == entry.mtime_sec:
        # racy check: same second as index write -> must re-hash
        if entry.mtime_sec >= index_mtime:
            return "changed"
        return "unchanged"
    return "changed"


def refresh_signature(entry: IndexEntry, path: Path) -> IndexEntry:
    """Re-capture a file's stat signature after re-hashing it."""
    st = stat_of(path)
    if st is None:
        return entry
    return IndexEntry(
        ctime_sec=int(st.st_ctime), ctime_nsec=st.st_ctime_ns % 1_000_000_000,
        mtime_sec=int(st.st_mtime), mtime_nsec=st.st_mtime_ns % 1_000_000_000,
        dev=st.st_dev, ino=st.st_ino, mode=entry.mode,
        uid=st.st_uid, gid=st.st_gid, size=st.st_size,
        oid=entry.oid, name=entry.name, stage=entry.stage,
        assume_valid=entry.assume_valid, extended=entry.extended,
    )