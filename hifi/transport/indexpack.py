"""hifi.transport.indexpack - index a received packfile.

When hifi fetches or clones, it receives a .pack with no .idx. This
module walks the pack, inflates every entry, computes oids for base
objects, and produces (oid, offset, crc) records for the idx writer.
"""

import zlib

from hifi.core.hash import compute_id
from hifi.core.pack import varint
from hifi.core.pack.idx import crc32


def index_entries(data):
    """(oid, offset, crc) for every base entry in a packfile body."""
    count = int.from_bytes(data[8:12], "big")
    pos = 12
    records = []
    for _ in range(count):
        entry_start = pos
        obj_type, size, pos = varint.decode_type_and_size(data, pos)
        if obj_type == 6:  # OFS_DELTA
            _, pos = varint.decode_offset(data, pos)
        elif obj_type == 7:  # REF_DELTA
            pos += 20
        d = zlib.decompressobj()
        payload = d.decompress(data[pos:])
        consumed = len(data) - pos - len(d.unused_data)
        pos += consumed
        if obj_type in (1, 2, 3, 4):
            type_name = varint.type_name(obj_type)
            oid = compute_id(type_name, payload)
            records.append((oid, entry_start, crc32(data[entry_start:pos])))
    return records