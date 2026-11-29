"""hifi.core.pack.store - the multiplexed object store.

One read API over two backends: loose objects and packs. Lookups check
loose first (fresh writes), then every pack idx. Writes always go loose;
repacking is an explicit maintenance operation (hifi pack, later).
"""

from pathlib import Path

from hifi.core.fs import atomic_write
from hifi.core.pack.idx import PackIndex
from hifi.core.pack.reader import PackReader
from hifi.core.pack.writer import DeltaPackWriter


class PackStore:
    """Loose + packed storage with one read interface."""

    def __init__(self, objects_dir):
        self.objects_dir = Path(objects_dir)
        self.packs_dir = self.objects_dir / "pack"
        self._packs = None  # list of (PackReader, idx_path, pack_path)

    # ---------- lazy pack discovery ----------

    def _load_packs(self):
        if self._packs is not None:
            return self._packs
        self._packs = []
        if self.packs_dir.is_dir():
            for idx_path in sorted(self.packs_dir.glob("*.idx")):
                pack_path = idx_path.with_suffix("")
                if not pack_path.exists():
                    continue
                idx = PackIndex.parse(idx_path.read_bytes())
                self._packs.append((PackReader(pack_path, idx), idx_path, pack_path))
        return self._packs

    def refresh(self):
        self._packs = None

    # ---------- reads ----------

    def loose_path(self, oid_hex):
        return self.objects_dir / oid_hex[:2] / oid_hex[2:]

    def has(self, oid_hex):
        if self.loose_path(oid_hex).is_file():
            return True
        return any(reader.has(oid_hex) for reader, _, _ in self._load_packs())

    def read(self, oid_hex):
        """(ObjectType, payload) from loose or pack storage."""
        loose = self.loose_path(oid_hex)
        if loose.is_file():
            from hifi.core.objects.encoding import decode_loose
            obj = decode_loose(loose.read_bytes())
            return obj.type, obj.payload
        for reader, _, _ in self._load_packs():
            if reader.has(oid_hex):
                return reader.read(oid_hex)
        raise KeyError(f"object not found: {oid_hex}")

    # ---------- writes ----------

    def write(self, obj_type, payload):
        """Write loose (always). Returns the oid."""
        from hifi.core.hash import compute_id
        from hifi.core.objects.encoding import encode_loose
        from hifi.core.objects.types import ObjectType

        if not isinstance(obj_type, ObjectType):
            obj_type = ObjectType(obj_type)
        oid = compute_id(obj_type.to_header(), payload)
        path = self.loose_path(oid)
        if path.is_file():
            return oid
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(path, encode_loose(obj_type, payload))
        return oid

    # ---------- packing ----------

    def iter_loose_oids(self):
        if not self.objects_dir.is_dir():
            return
        for sub in sorted(self.objects_dir.iterdir()):
            if len(sub.name) == 2 and sub.is_dir():
                for f in sorted(sub.iterdir()):
                    yield sub.name + f.name

    def repack_all(self):
        """Pack every loose object into one pack (maintenance op)."""
        from hifi.core.objects.types import ObjectType

        writer = DeltaPackWriter()
        oids = list(self.iter_loose_oids())
        for oid in oids:
            obj_type, payload = self.read(oid)
            writer.add(oid, obj_type.to_header(), payload)

        pack_bytes, idx_bytes = writer.write()
        self.packs_dir.mkdir(parents=True, exist_ok=True)
        name = "pack-" + str(len(oids)) + "-" + str(abs(hash(tuple(oids))) % 10**8)
        pack_path = self.packs_dir / (name + ".pack")
        idx_path = self.packs_dir / (name + ".idx")
        atomic_write(pack_path, pack_bytes)
        atomic_write(idx_path, idx_bytes)

        # loose objects are now redundant for these oids; delete them
        for oid in oids:
            self.loose_path(oid).unlink(missing_ok=True)
        self.refresh()
        return name