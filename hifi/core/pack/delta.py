"""hifi.core.pack.delta - the delta instruction stream.

A delta encodes a target object as a series of copies from a base object
plus literal inserts. The stream starts with two size varints (source and
target), then instructions:

    copy (op & 0x80): op bits 0..3 select which offset/size bytes follow;
      absent offset bytes default to 0, absent size bytes default to 1
    insert (op & 0x7F): op literal bytes follow
    op == 0: reserved, invalid

The encoder uses a simple greedy longest-match walk, which is sufficient
for hifi's current selection policy and produces valid streams any
compliant reader can apply.
"""

from hifi.core.pack.varint import decode as decode_varint
from hifi.core.pack.varint import encode_size


def encode_delta(base, target):
    """Produce a delta stream that turns `base` into `target`."""
    if not target and not base:
        return encode_size(0) + encode_size(0)

    out = bytearray(encode_size(len(base)) + encode_size(len(target)))

    i = 0
    n = len(target)
    pending = bytearray()  # literal bytes waiting for an insert op

    def flush_insert():
        nonlocal pending
        while pending:
            chunk = pending[:127]
            out.append(len(chunk))
            out += chunk
            del pending[:len(chunk)]

    while i < n:
        # longest match of target[i:] starting anywhere in base
        best_len = 0
        best_off = 0
        start = 0
        b = base
        # simple: find the longest match at each candidate position
        for j in range(len(b)):
            length = 0
            while (j + length < len(b) and i + length < n
                   and b[j + length] == target[i + length]):
                length += 1
            if length > best_len:
                best_len = length
                best_off = j
        if best_len >= 16:  # copies shorter than this rarely pay off
            flush_insert()
            out += _copy_op(best_off, best_len)
            i += best_len
        else:
            pending.append(target[i])
            i += 1
    flush_insert()
    return bytes(out)


def _copy_op(offset, size):
    """Encode one copy instruction."""
    op = 0x80
    out = bytearray()
    offset_bytes = bytearray()
    for shift in (0, 8, 16, 24):
        byte = (offset >> shift) & 0xFF
        if byte:
            offset_bytes.append(byte)
    # offset bytes are selected by bits 0..3, lowest first present

    # Build the op byte by selecting which bytes are present
    present = []
    for idx in range(4):
        byte = (offset >> (8 * idx)) & 0xFF
        present.append(byte)

    op_bits = 0
    offset_field = bytearray()
    for idx, byte in enumerate(present):
        if byte:
            op_bits |= 1 << idx
            offset_field.append(byte)

    size_field = bytearray()
    for idx in range(3):
        byte = (size >> (8 * idx)) & 0xFF
        if byte:
            op_bits |= 0x10 << idx
            size_field.append(byte)

    out.append(op | op_bits)
    out += offset_field
    out += size_field
    return bytes(out)


def apply_delta(base, delta):
    """Apply a delta stream; returns the reconstructed target bytes."""
    src_size, offset = decode_varint(delta, 0)
    tgt_size, offset = decode_varint(delta, offset)
    if src_size != len(base):
        raise ValueError(f"delta expects base of {src_size} bytes, got {len(base)}")

    out = bytearray()
    n = len(delta)
    while offset < n:
        op = delta[offset]
        offset += 1
        if op == 0:
            raise ValueError("reserved delta op 0x00 encountered")
        if op & 0x80:
            # copy
            cp_off = 0
            cp_size = 0
            for bit in range(4):
                if op & (1 << bit):
                    cp_off |= delta[offset] << (8 * bit)
                    offset += 1
            for bit in range(3):
                if op & (0x10 << bit):
                    cp_size |= delta[offset] << (8 * bit)
                    offset += 1
            if cp_size == 0:
                cp_size = 0x10000  # size 0 with size-bytes absent means 64K
            if cp_off + cp_size > len(base):
                raise ValueError("copy range runs past end of base")
            out += base[cp_off:cp_off + cp_size]
        else:
            count = op & 0x7F
            out += delta[offset:offset + count]
            offset += count

    if len(out) != tgt_size:
        raise ValueError(f"delta produced {len(out)} bytes, header promised {tgt_size}")
    return bytes(out)