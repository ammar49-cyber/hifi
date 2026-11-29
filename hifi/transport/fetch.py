"""hifi.transport.fetch - the fetch engine.

One entry point: Fetcher.fetch(transport, remote_name). Negotiates
wants, stores the received pack, and updates refs/remotes/ entries.
Works over any transport exposing list_refs() and fetch_pack().
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from hifi.core.fs import atomic_write
from hifi.core.refs.names import RefName
from hifi.transport.indexpack import index_entries


@dataclass
class FetchResult:
    fetched_refs: list = field(default_factory=list)  # (remote, local, oid)
    object_count: int = 0


class Fetcher:
    def __init__(self, git_dir):
        self.git_dir = Path(git_dir)

    def fetch(self, transport, remote_name="origin"):
        """Fetch every advertised ref into refs/remotes/<remote>/."""
        advertised = transport.list_refs()
        wants = [oid for oid, name in advertised if name != "HEAD"]

        if not wants:
            return FetchResult()

        pack_bytes = transport.fetch_pack(wants)
        count = self._store_pack(pack_bytes)
        result = FetchResult(object_count=count)

        for oid, name in advertised:
            if name == "HEAD" or not name.startswith("refs/"):
                continue
            short = RefName(name).short
            local = f"refs/remotes/{remote_name}/{short}"
            atomic_write(self.git_dir / local, (oid + "\n").encode())
            result.fetched_refs.append((name, local, oid))
        return result

    def _store_pack(self, pack_bytes):
        """Write the received pack + generate its idx. Returns entry count."""
        import hashlib
        from hifi.core.pack.idx import PackIndex

        packs_dir = self.git_dir / "objects" / "pack"
        packs_dir.mkdir(parents=True, exist_ok=True)
        name = "pack-" + hashlib.sha1(pack_bytes[:64]).hexdigest()[:12]

        records = index_entries(pack_bytes)
        atomic_write(packs_dir / f"{name}.pack", pack_bytes)
        idx = PackIndex.build(records, pack_checksum=pack_bytes[-20:])
        atomic_write(packs_dir / f"{name}.idx", idx.serialize())
        return len(records)