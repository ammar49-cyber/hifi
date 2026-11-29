"""hifi.core.pack.reader - parse .pack files and resolve entries.

Reads the entry stream: base objects (zlib stored form), OFS_DELTA
(offset-based), and REF_DELTA (oid-based). Deltas apply recursively with
a depth cap to bound pathological chains.
"""

import hashlib
import zlib

from hifi.core.hash import stored_form
from hifi.core.objects.types import ObjectType
from hifi.core.pack.delta import apply_delta
from hifi.core.pack import varint

PACK_MAGIC = b"PACK"
PACK_VERSION = 2
TRAILER_SIZE = 20
MAX_DELTA_DEPTH = 50


class PackReader:
    def __init__(self, pack_path, index):
        """index: a PackIndex with offsets for this pack."""
        self.path = str(pack_path)
        self.index = index
        self._data = None
        self._entry_cache = {}  # offset -> (oid, type_name, payload)

    @property
    def data(self):
        if self._data is None:
            with open(self.path, "rb") as f:
                self._data = f.read()
            self._verify_trailer()
        return self._data

    def _verify_trailer(self):
        if self._data[:4] != PACK_MAGIC:
            raise ValueError(f"bad pack magic: {self._data[:4]!r}")
        version, count = unpack_u32(self._data[4:8]), unpack_u32(self._data[8:12])
        if version != PACK_VERSION:
            raise ValueError(f"unsupported pack version: {version}")
        expected = self._data[-TRAILER_SIZE:]
        actual = hashlib.sha1(self._data[:-TRAILER_SIZE]).digest()
        if expected != actual:
            raise ValueError("pack checksum mismatch - file corrupt")
        self._count = count

    # ---------- object access ----------

    def has(self, oid_hex):
        return self.index.find(oid_hex) is not None

    def read(self, oid_hex):
        """(ObjectType, payload) for an oid in this pack."""
        offset = self.index.find(oid_hex)
        if offset is None:
            raise KeyError(f"oid not in this pack: {oid_hex}")
        type_name, payload = self._entry_at(offset, depth=0)
        return ObjectType(type_name), payload

    def _entry_at(self, offset, depth):
        if offset in self._entry_cache:
            return self._entry_cache[offset]
        if depth > MAX_DELTA_DEPTH:
            raise ValueError("delta chain too deep")

        obj_type, size, pos = varint.decode_type_and_size(self.data, offset)

        if obj_type in (1, 2, 3, 4):
            payload = _inflate(self.data, pos, size)
            result = (varint.type_name(obj_type), payload)
        elif obj_type == 6:  # OFS_DELTA
            distance, pos = varint.decode_offset(self.data, pos)
            base_offset = offset - distance
            base_type_name, base_payload = self._entry_at(base_offset, depth + 1)
            delta = _inflate(self.data, pos, size)
            payload = apply_delta(base_payload, delta)
            result = (base_type_name, payload)
        elif obj_type == 7:  # REF_DELTA
            base_oid = self.data[pos:pos + 20].hex()
            pos += 20
            base_offset = self.index.find(base_oid)
            if base_offset is None:
                raise ValueError(f"REF_DELTA base not in pack: {base_oid}")
            base_type_name, base_payload = self._entry_at(base_offset, depth + 1)
            delta = _inflate(self.data, pos, size)
            payload = apply_delta(base_payload, delta)
            result = (base_type_name, payload)
        else:
            raise ValueError(f"bad entry type in pack: {obj_type}")

        self._entry_cache[offset] = result
        return result


def unpack_u32(data):
    return int.from_bytes(data, "big")


def _inflate(data, offset, expected_size):
    """Inflate a zlib stream starting anywhere in `data`.

    Uses a decompressobj so trailing pack bytes (the next entry) are not
    consumed as part of the stream.
    """
    d = zlib.decompressobj()
    out = d.decompress(data[offset:])
    if len(out) != expected_size:
        raise ValueError(
            f"inflated entry has {len(out)} bytes, header promised {expected_size}")
    return out