"""hifi.core.refs.reflog — append-only ref update history.

Reproduces: .git/logs/<ref> files. One entry per line:

    <old-oid> <new-oid> <name> <email> <ts> <tz>\\t<message>\\n

HEAD's log lives at .git/logs/HEAD. Branch creation writes the first entry
with old-oid = all zeros. hifi appends the same way git does, so `git reflog`
reads hifi-written logs natively.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hifi.core.fs import ensure_dir
from hifi.core.refs.names import RefName
from hifi.core.objects.signatures import Signature

NULL_OID = "0" * 40
LOGS_DIR = "logs"


def reflog_path_for(git_dir: Path, ref: RefName) -> Path:
    """Where the log for a ref lives: .git/logs/refs/heads/main or .git/logs/HEAD."""
    return Path(git_dir) / LOGS_DIR / ref.relpath


@dataclass(frozen=True)
class RefLogEntry:
    """One historical ref update."""

    old_oid: str
    new_oid: str
    signature: Signature
    message: str

    def serialize(self) -> str:
        return (
            f"{self.old_oid} {self.new_oid} {self.signature.serialize()}"
            f"\\t{self.message}\\n"
        )

    @classmethod
    def parse(cls, line: str) -> "RefLogEntry":
        meta, _, message = line.rstrip("\\n").partition("\\t")
        parts = meta.split(" ")
        if len(parts) < 4:
            raise ValueError(f"malformed reflog entry: {line!r}")
        # name may contain spaces: everything between the two oids and
        # the trailing "<email> <ts> <tz>" — git parses right-to-left
        old_oid, new_oid = parts[0], parts[1]
        tz = parts[-1]
        ts = parts[-2]
        email = parts[-3].rstrip(">")
        email = email[1:] if email.startswith("<") else email  # tolerate '<x>'
        name = " ".join(parts[2:-3])
        sig = Signature(name=name, email=email, timestamp=int(ts), tz_offset=tz)
        return cls(old_oid=old_oid, new_oid=new_oid, signature=sig, message=message)


class RefLog:
    """Append and read the reflog for one ref."""

    def __init__(self, git_dir: Path, ref: RefName) -> None:
        self.git_dir = Path(git_dir)
        self.ref = ref
        self.path = reflog_path_for(git_dir, ref)

    def exists(self) -> bool:
        return self.path.is_file()

    def append(self, old_oid: str, new_oid: str, sig: Signature, message: str) -> None:
        """Add an entry — mirroring git's logallrefupdates behavior."""
        ensure_dir(self.path.parent)
        entry = RefLogEntry(old_oid=old_oid, new_oid=new_oid, signature=sig, message=message)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(entry.serialize())

    def entries(self) -> "list[RefLogEntry]":
        """All entries, oldest first (git reflog prints newest first)."""
        if not self.path.is_file():
            return []
        out = []
        for line in self.path.read_text().splitlines():
            if line:
                out.append(RefLogEntry.parse(line))
        return out

    def latest(self) -> RefLogEntry | None:
        entries = self.entries()
        return entries[-1] if entries else None