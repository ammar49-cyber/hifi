"""hifi.core.pack.varint - git-style variable-length integers.

Packs use one varint encoding everywhere: 7 bits of payload per byte,
little-endian order, continuation flag in the top bit. The object-type
field rides in the first byte bits 6..4 (types 1..7).
"""

TYPE_COMMIT = 1
TYPE_TREE = 2
TYPE_BLOB = 3
TYPE_TAG = 4
TYPE_OFS_DELTA = 6
TYPE_REF_DELTA = 7

_TYPE_NAMES = {1: "commit", 2: "tree", 3: "blob", 4: "tag"}


def encode_size(size):
    """Standard size varint (7 bits per byte, little-endian)."""
    if size < 0:
        raise ValueError("size varints are unsigned")
    out = bytearray()
    while True:
        byte = size & 0x7F
        size >>= 7
        if size:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def encode_type_and_size(obj_type, size):
    """Pack entry header: 4-bit size field in byte 0, type in bits 6..4."""
    if not (1 <= obj_type <= 7):
        raise ValueError(f"bad pack object type: {obj_type}")
    if size < 0:
        raise ValueError("size varints are unsigned")

    first = (obj_type << 4) | (size & 0x0F)
    size >>= 4
    if size == 0:
        return bytes([first])

    out = bytearray([first | 0x80])
    while True:
        byte = size & 0x7F
        size >>= 7
        if size:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def decode(data, offset):
    """Decode a plain size varint; returns (value, next_offset)."""
    value = 0
    shift = 0
    while True:
        if offset >= len(data):
            raise ValueError("varint runs past end of data")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, offset
        shift += 7


def decode_type_and_size(data, offset):
    """Decode an entry header; returns (type, size, next_offset)."""
    if offset >= len(data):
        raise ValueError("pack entry header runs past end")
    first = data[offset]
    offset += 1
    obj_type = (first >> 4) & 0x07
    size = first & 0x0F
    shift = 4
    while first & 0x80:
        if offset >= len(data):
            raise ValueError("pack entry header varint truncated")
        first = data[offset]
        offset += 1
        size |= (first & 0x7F) << shift
        shift += 7
    return obj_type, size, offset


def encode_offset(distance):
    """OFS_DELTA distance encoding (big-endian, MSB-first continuation).

    Unlike size varints this one is most-significant-first: each byte
    holds the highest bits, and the encoding subtracts one per
    continuation byte.
    """
    if distance <= 0:
        raise ValueError("offset must be positive")
    out = [distance & 0x7F]
    distance >>= 7
    while distance:
        distance -= 1
        out.append(0x80 | (distance & 0x7F))
        distance >>= 7
    return bytes(reversed(out))


def decode_offset(data, offset):
    """Decode an OFS_DELTA distance; returns (distance, next_offset)."""
    byte = data[offset]
    offset += 1
    value = byte & 0x7F
    while byte & 0x80:
        byte = data[offset]
        offset += 1
        value = ((value + 1) << 7) | (byte & 0x7F)
    return value, offset


def type_name(obj_type):
    try:
        return _TYPE_NAMES[obj_type]
    except KeyError:
        raise ValueError(f"not a base object type: {obj_type}") from None