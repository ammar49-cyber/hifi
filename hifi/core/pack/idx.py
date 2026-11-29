"""hifi.core.pack.idx - the v2 pack index.

The idx maps object ids to offsets inside a pack, with a 256-entry
fanout table on top for O(log n) lookups by first byte. Layout:

    magic ff 74 4f 63, u32 version=2
    256 u32 fanout (cumulative counts, entry[255] == total)
    N times 20-byte sorted oids
    N u32 CRC32 of each packed entry
    N u32 offsets (high bit set -> large-offset table index)
    large-offset u64 table
    pack checksum (20 bytes), idx checksum (20 bytes)

Writers also live here for hifi-created packs; CRCs are computed over
the packed entry bytes as stored in the pack.
"""

import binascii
import hashlib
import struct


MAGIC = b"\xfftOc"
VERSION = 2
FANOUT_ENTRIES = 256
OID_SIZE = 20


class PackIndex:
    def __init__(self):
        self.oids = []          # sorted
        self.crcs = []           # parallel to oids
        self.offsets = []       # parallel to oids
        self.pack_checksum = b""

    # ---------- construction ----------

    @classmethod
    def build(cls, entries, pack_checksum):
        """entries: iterable of (oid_hex, offset, crc32) - sorted by oid."""
        idx = cls()
        for oid_hex, offset, crc in sorted(entries):
            idx.oids.append(oid_hex)
            idx.offsets.append(offset)
            idx.crcs.append(crc)
        idx.pack_checksum = pack_checksum
        return idx

    # ---------- serialization ----------

    def serialize(self):
        n = len(self.oids)
        fanout = [0] * FANOUT_ENTRIES
        for oid_hex in self.oids:
            fanout[int(oid_hex[:2], 16)] += 1
        # cumulative
        running = 0
        cum = []
        for count in fanout:
            running += count
            cum.append(running)

        out = bytearray()
        out += MAGIC + struct.pack(">I", VERSION)
        for c in cum:
            out += struct.pack(">I", c)
        for oid_hex in self.oids:
            out += bytes.fromhex(oid_hex)
        for crc in self.crcs:
            out += struct.pack(">I", crc & 0xFFFFFFFF)
        large = []
        for off in self.offsets:
            if off < 0x80000000:
                out += struct.pack(">I", off)
            else:
                out += struct.pack(">I", 0x80000000 | len(large))
                large.append(off)
        for off in large:
            out += struct.pack(">Q", off)
        out += self.pack_checksum
        out += hashlib.sha1(bytes(out)).digest()
        return bytes(out)

    # ---------- reading ----------

    @classmethod
    def parse(cls, data):
        if data[:4] != MAGIC:
            raise ValueError(f"bad idx magic: {data[:4]!r}")
        version = struct.unpack(">I", data[4:8])[0]
        if version != VERSION:
            raise ValueError(f"unsupported idx version: {version}")

        idx = cls()
        total = struct.unpack(">I", data[8 + 4 * 255:12 + 4 * 255])[0]

        base = 8 + 4 * FANOUT_ENTRIES
        oids_start = base
        crcs_start = base + OID_SIZE * total
        offsets_start = crcs_start + 4 * total

        idx.oids = [
            data[oids_start + OID_SIZE * i: oids_start + OID_SIZE * (i + 1)].hex()
            for i in range(total)
        ]
        idx.crcs = list(struct.unpack(
            f">{total}I", data[crcs_start:crcs_start + 4 * total]))
        idx.offsets = list(struct.unpack(
            f">{total}I", data[offsets_start:offsets_start + 4 * total]))
        # resolve large offsets lazily by scanning for high-bit entries
        large_start = offsets_start + 4 * total
        large_table = []
        pos = large_start
        while pos + 8 <= len(data) - 40:
            large_table.append(struct.unpack(">Q", data[pos:pos + 8])[0])
            pos += 8
        for i, off in enumerate(idx.offsets):
            if off & 0x80000000:
                idx.offsets[i] = large_table[off & 0x7FFFFFFF]
        idx.pack_checksum = data[len(data) - 40:len(data) - 20]
        return idx

    # ---------- lookup ----------

    def find(self, oid_hex):
        """Offset of an oid inside the pack, or None."""
        lo, hi = 0, len(self.oids) - 1
        target = bytes.fromhex(oid_hex)
        oids_bytes = [bytes.fromhex(o) for o in self.oids]
        while lo <= hi:
            mid = (lo + hi) // 2
            if oids_bytes[mid] == target:
                return self.offsets[mid]
            if oids_bytes[mid] < target:
                lo = mid + 1
            else:
                hi = mid - 1
        return None


def crc32(data):
    return binascii.crc32(data) & 0xFFFFFFFF