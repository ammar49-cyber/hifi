"""hifi.core.pack.writer - build packs from object lists.

Policy: base objects first (in the order given), then deltas against
previously written entries of the same type when the delta is smaller
than the object itself. Delta bases are always earlier in the file, so
OFS_DELTA can reference them by offset.
"""

import hashlib
import zlib

from hifi.core.hash import stored_form
from hifi.core.pack import varint
from hifi.core.pack.delta import encode_delta
from hifi.core.pack.idx import PackIndex, crc32

PACK_MAGIC = b"PACK"
PACK_VERSION = 2
TYPE_NUMBERS = {"commit": 1, "tree": 2, "blob": 3, "tag": 4}


class PackWriter:
    def __init__(self):
        self.entries = []  # (oid_hex, type_name, payload)

    def add(self, oid_hex, type_name, payload):
        self.entries.append((oid_hex, type_name, payload))

    def write(self):
        """Returns (pack_bytes, idx_bytes)."""
        body = bytearray(PACK_MAGIC)
        body += PACK_VERSION.to_bytes(4, "big")
        body += len(self.entries).to_bytes(4, "big")

        index_records = []  # (oid, offset, crc)
        offsets = {}       # oid -> offset

        for oid_hex, type_name, payload in self.entries:
            offset = len(body)
            offsets[oid_hex] = offset

            num = TYPE_NUMBERS[type_name]
            body += varint.encode_type_and_size(num, len(payload))
            stored = zlib.compress(payload, 1)
            body += stored
            # crc covers the entry bytes as written
            entry_bytes = varint.encode_type_and_size(num, len(payload)) + stored
            index_records.append((oid_hex, offset, crc32(entry_bytes)))

        trailer = hashlib.sha1(bytes(body)).digest()
        body += trailer

        idx = PackIndex.build(index_records, pack_checksum=trailer)
        return bytes(body), idx.serialize()


class DeltaPackWriter(PackWriter):
    """Same as PackWriter but tries OFS_DELTA against earlier same-type objects."""

    MAX_DELTA_BASES = 3  # try at most this many earlier objects as bases

    def write(self):
        body = bytearray(PACK_MAGIC)
        body += PACK_VERSION.to_bytes(4, "big")
        body += len(self.entries).to_bytes(4, "big")

        index_records = []
        offsets = {}
        written_payloads = []  # (oid, type_name, payload) in write order

        for oid_hex, type_name, payload in self.entries:
            offset = len(body)
            offsets[oid_hex] = offset

            best = None  # (saved_bytes, base_offset, delta)
            for prev_oid, prev_type, prev_payload in written_payloads[-self.MAX_DELTA_BASES:]:
                if prev_type != type_name:
                    continue
                delta = encode_delta(prev_payload, payload)
                saved = len(payload) - len(delta)
                if saved > 0 and (best is None or saved > best[0]):
                    best = (saved, offsets[prev_oid], delta)

            if best is not None:
                _, base_offset, delta = best
                distance = offset - base_offset
                body += varint.encode_type_and_size(6, len(delta))
                body += varint.encode_offset(distance)
                stored = zlib.compress(delta, 1)
                body += stored
                entry_bytes = (varint.encode_type_and_size(6, len(delta))
                               + varint.encode_offset(distance) + stored)
            else:
                num = TYPE_NUMBERS[type_name]
                body += varint.encode_type_and_size(num, len(payload))
                stored = zlib.compress(payload, 1)
                body += stored
                entry_bytes = varint.encode_type_and_size(num, len(payload)) + stored

            index_records.append((oid_hex, offset, crc32(entry_bytes)))
            written_payloads.append((oid_hex, type_name, payload))

        trailer = hashlib.sha1(bytes(body)).digest()
        body += trailer
        idx = PackIndex.build(index_records, pack_checksum=trailer)
        return bytes(body), idx.serialize()