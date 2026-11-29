"""hifi.transport.local - local file transport.

Serves two purposes: the file:// transport for fetch/clone against a
local path (used by tests and offline workflows), and an in-process
server for protocol tests. The remote is just a hifi/git repository on
disk; "upload-pack" is simulated by reading refs + packing objects.
"""

from __future__ import annotations

from pathlib import Path

from hifi.core.objects.store import ObjectStore
from hifi.core.objects.types import ObjectType
from hifi.core.pack.writer import DeltaPackWriter
from hifi.core.refs.files import LooseRefFile, list_loose_refs
from hifi.core.refs.head import Head
from hifi.core.refs.names import RefName
from hifi.core.refs.packed import PackedRefs


class LocalTransport:
    """Talks to a repository reachable through the filesystem."""

    def __init__(self, path):
        self.path = Path(path)
        if not (self.path / ".git").is_dir() and not (self.path / ".hifi").is_dir():
            # maybe the path itself is a git dir (bare)
            if (self.path / "HEAD").is_file():
                self.git_dir = self.path
                return
            raise ValueError(f"not a repository: {self.path}")
        self.git_dir = self.path / (".git" if (self.path / ".git").is_dir() else ".hifi")

    # ---------- ref advertisement ----------

    def list_refs(self):
        """[(oid, refname)] - HEAD first, then sorted refs."""
        out = []
        head = Head(self.git_dir)
        try:
            state = head.state()
            if state.oid is not None:
                out.append((state.oid, "HEAD"))
        except Exception:
            pass

        packed = PackedRefs(self.git_dir)
        merged = {}
        for entry in packed.all():
            merged[entry.ref.full] = entry.oid
        for ref in list_loose_refs(self.git_dir):
            oid = LooseRefFile(self.git_dir, ref).read_oid()
            if oid is not None:
                merged[ref.full] = oid
        for full in sorted(merged):
            out.append((merged[full], full))
        return out

    # ---------- pack generation ----------

    def make_pack(self, want_oids, have_oids=()):
        """Build a pack containing every object reachable from wants
        that is not reachable from haves."""
        store = ObjectStore(self.git_dir)
        send = set()
        for oid in want_oids:
            _collect_reachable(store, oid, send)
        for oid in have_oids:
            _collect_reachable(store, oid, send, stop_at=send)

        writer = DeltaPackWriter()
        for oid in sorted(send):
            obj_type, payload = store.read(oid)
            writer.add(oid, obj_type.to_header(), payload)
        return writer.write()  # (pack_bytes, idx_bytes)


def _collect_reachable(store, oid, collected, stop_at=frozenset()):
    """Walk commits/trees, collecting object ids; stops at known haves."""
    stack = [oid]
    seen = set()
    while stack:
        current = stack.pop()
        if current in seen or current in stop_at:
            continue
        seen.add(current)
        try:
            obj_type, payload = store.read(current)
        except KeyError:
            continue
        collected.add(current)
        if obj_type is ObjectType.COMMIT:
            for line in payload.split(b"\\n"):
                if line.startswith(b"tree "):
                    stack.append(line[5:45].decode())
                elif line.startswith(b"parent "):
                    stack.append(line[7:47].decode())
                elif not line:
                    break
        elif obj_type is ObjectType.TREE:
            from hifi.core.objects.trees import Tree
            for entry in Tree.parse(payload).entries:
                stack.append(entry.oid)