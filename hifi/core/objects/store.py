"""hifi.core.objects.store — the object database (loose objects).

Reproduces: git's loose object storage layer:
  - objects live at .git/objects/<first-2-hex>/<remaining-38-hex>
  - files are zlib-deflated loose-format bytes
  - writes are atomic and skip already-present objects (idempotent)
  - directories created on demand; object files never modified after write

Packfile-backed lookup arrives in Phase 5; the interface stays the same.
"""

from __future__ import annotations

from pathlib import Path

from hifi.core.hash import compute_id, stored_form
from hifi.core.objects.encoding import LooseObject, decode_loose, encode_loose
from hifi.core.objects.types import ObjectType


class ObjectStore:
    """Read/write access to a repository's loose object database."""

    def __init__(self, git_dir: Path) -> None:
        self.git_dir = Path(git_dir)
        self.objects_dir = self.git_dir / "objects"

    # ---------- paths ----------

    def path_for(self, oid: str) -> Path:
        """Fan-out path of an object id."""
        return self.objects_dir / oid[:2] / oid[2:]

    # ---------- reads ----------

    def exists(self, oid: str) -> bool:
        return self.path_for(oid).is_file()

    def read(self, oid: str) -> LooseObject:
        """Load a loose object by id; KeyError if missing, ValueError if corrupt."""
        path = self.path_for(oid)
        if not path.is_file():
            raise KeyError(f"object not found: {oid}")
        return decode_loose(path.read_bytes())

    def read_type(self, oid: str) -> ObjectType:
        return self.read(oid).type

    def iter_oids(self) -> "iter[str]":
        """Iterate all loose object ids present (packs excluded until Phase 5)."""
        if not self.objects_dir.is_dir():
            return
        for sub in sorted(self.objects_dir.iterdir()):
            if len(sub.name) == 2 and sub.is_dir():
                for f in sorted(sub.iterdir()):
                    yield sub.name + f.name

    # ---------- writes ----------

    def write(self, obj_type: ObjectType, payload: bytes) -> str:
        """Store an object loosely; returns its id. Idempotent."""
        oid = compute_id(obj_type.to_header(), payload)
        if self.exists(oid):
            return oid  # content-addressed: already stored, nothing to do

        path = self.path_for(oid)
        path.parent.mkdir(parents=True, exist_ok=True)

        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(encode_loose(obj_type, payload))
        tmp.replace(path)  # atomic: never leave half-written objects
        return oid

    # ---------- helpers ----------

    def verify(self, oid: str) -> bool:
        """Recompute an object's id from its bytes; False on mismatch."""
        obj = self.read(oid)
        return compute_id(obj.type.to_header(), obj.payload) == oid

    def stored_bytes(self, obj_type: str, payload: bytes) -> bytes:
        """Expose stored_form for pack writers/tests (Phase 5 will reuse)."""
        return stored_form(obj_type, payload)