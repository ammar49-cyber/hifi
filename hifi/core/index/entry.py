"""hifi.core.index.entry — one staged path.

An index entry pairs a worktree path with its staged object id plus the
stat signature captured at add time. The signature is what lets `status`
skip re-hashing files that obviously haven't changed.

On-disk layout (v2, big-endian fields; see docs/phase-3-index.md):

    ctime_sec ctime_nsec mtime_sec mtime_nsec
    dev ino mode uid gid size          (u32 each)
    oid                              (20 bytes)
    flags                             (u16: stage + name length)
    name + NUL padding                (entry multiple of 8, min 1 NUL)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, replace
from pathlib import Path

NAME_LENGTH_MASK = 0x0FFF  # 12 bits of name length
STAGE_SHIFT = 12
STAGE_MASK = 0x03
EXTENDED_FLAG = 0x4000

# fixed part: 10 u32s + 20 oid bytes + 2 flag bytes
FIXED_SIZE = 62


@dataclass
class IndexEntry:
    """A staged path with its stat signature and object id."""

    ctime_sec: int
    ctime_nsec: int
    mtime_sec: int
    mtime_nsec: int
    dev: int
    ino: int
    mode: int
    uid: int
    gid: int
    size: int
    oid: str
    name: str
    stage: int = 0  # 0 normal; 1..3 conflict stages
    assume_valid: bool = False
    extended: bool = False

    # ---------- serialization ----------

    def serialize(self, prev_name: str | None = None) -> bytes:
        """v2/v3 wire form. `prev_name` is used by v4 prefix compression."""
        if self.stage not in (0, 1, 2, 3):
            raise ValueError(f"invalid stage: {self.stage}")
        name_bytes = self.name.encode("utf-8")
        if len(name_bytes) > NAME_LENGTH_MASK:
            # long paths store 0x0FFF in the length field; parser recovers
            # the real length from the NUL terminator
            flags_len = NAME_LENGTH_MASK
        else:
            flags_len = len(name_bytes)

        flags = flags_len | (self.stage << STAGE_SHIFT)
        if self.assume_valid:
            flags |= 0x8000
        if self.extended:
            flags |= EXTENDED_FLAG

        fixed = struct.pack(
            ">10I20sH",
            self.ctime_sec & 0xFFFFFFFF, self.ctime_nsec & 0xFFFFFFFF,
            self.mtime_sec & 0xFFFFFFFF, self.mtime_nsec & 0xFFFFFFFF,
            self.dev & 0xFFFFFFFF, self.ino & 0xFFFFFFFF,
            self.mode, self.uid & 0xFFFFFFFF, self.gid & 0xFFFFFFFF,
            self.size & 0xFFFFFFFF,
            bytes.fromhex(self.oid),
            flags,
        )
        # pad to multiple of 8 with at least one NUL
        total = FIXED_SIZE + len(name_bytes) + 1
        pad = 8 - (total % 8) if total % 8 else 0
        return fixed + name_bytes + b"\x00" * (1 + pad - 1)

    # ---------- construction from the filesystem ----------

    @classmethod
    def from_stat(cls, path: Path, oid: str, stat_result) -> "IndexEntry":
        """Capture a file's stat signature the moment it is staged."""
        st = stat_result
        mode = st.st_mode & 0o170000  # normalize: file type bits only for now
        if st.st_mode & 0o100:
            mode |= 0o755 if st.st_mode & 0o111 else 0o644
        return cls(
            ctime_sec=int(getattr(st, "st_ctime", 0)),
            ctime_nsec=int(getattr(st, "st_ctime_ns", 0)) % 1_000_000_000,
            mtime_sec=int(getattr(st, "st_mtime", 0)),
            mtime_nsec=int(getattr(st, "st_mtime_ns", 0)) % 1_000_000_000,
            dev=int(getattr(st, "st_dev", 0)),
            ino=int(getattr(st, "st_ino", 0)),
            mode=mode,
            uid=int(getattr(st, "st_uid", 0)),
            gid=int(getattr(st, "st_gid", 0)),
            size=int(getattr(st, "st_size", 0)),
            oid=oid,
            name=str(path),
            stage=0,
        )

    # ---------- comparison for stat-cache checks ----------

    def stat_matches(self, st) -> bool:
        """True when the file's stat signature says 'probably unchanged'.

        This is a heuristic by design: if it says False, callers re-hash;
        if it says True, callers may still re-hash on size mismatch. Racing
        within the same second is why the nanosecond fields exist.
        """
        return (
            self.size == int(getattr(st, "st_size", -1))
            and self.mtime_sec == int(getattr(st, "st_mtime", 0))
            and (self.mtime_nsec == int(getattr(st, "st_mtime_ns", 0)) % 1_000_000_000
                 or self.mtime_sec != int(getattr(st, "st_mtime", 0)))
        )

    def with_stage(self, stage: int) -> "IndexEntry":
        return replace(self, stage=stage)

    def sort_key(self) -> tuple[str, int]:
        """Index entries sort by (name, stage)."""
        return (self.name, self.stage)