"""hifi.transport.pktline - pkt-line framing.

Every protocol message is a packet: a 4-hex-digit total-length prefix
(including the prefix itself), then payload bytes, then a newline.

    0011hello world + newline

Length 0000 is flush: end of a message section. Other special prefixes
(delim 0001, response-end 0002) belong to protocol v2; hifi reads them
but speaks v0/v1 on the wire.
"""

MAX_PAYLOAD = 65516  # 65520 minus the 4-byte prefix

FLUSH = b"0000"
DELIM = b"0001"
RESPONSE_END = b"0002"


class PacketType:
    DATA = "data"
    FLUSH = "flush"
    DELIM = "delim"
    RESPONSE_END = "response-end"


def encode(payload):
    """Wrap bytes in one pkt (caller adds the trailing newline)."""
    if len(payload) + 4 > 0xFFFF:
        raise ValueError("pkt too long")
    return f"{len(payload) + 4:04x}".encode() + payload


def write_pkt(data, include_newline=True):
    """Encode one data pkt. Strings get the trailing newline by default."""
    if include_newline and not data.endswith(b"\n"):
        data = data + b"\n"
    return encode(data)


def flush_pkt():
    return FLUSH


def read_pkt(stream):
    """Read one pkt from a binary stream.

    Returns (kind, payload) - payload is None for control pkts.
    """
    prefix = stream.read(4)
    if len(prefix) < 4:
        raise ValueError("stream ended mid pkt prefix")

    if prefix == FLUSH:
        return PacketType.FLUSH, None
    if prefix == DELIM:
        return PacketType.DELIM, None
    if prefix == RESPONSE_END:
        return PacketType.RESPONSE_END, None

    try:
        length = int(prefix, 16)
    except ValueError:
        raise ValueError(f"bad pkt prefix: {prefix!r}") from None
    if length < 4:
        raise ValueError(f"pkt length below minimum: {length}")
    payload = stream.read(length - 4)
    if len(payload) < length - 4:
        raise ValueError("stream ended mid pkt payload")
    return PacketType.DATA, payload


def iter_payloads(stream):
    """Yield data pkt payloads until a flush pkt (not yielded)."""
    while True:
        kind, payload = read_pkt(stream)
        if kind != PacketType.DATA:
            return
        yield payload