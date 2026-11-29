"""hifi.core.transport.pktline - the pkt-line framing format.

Every smart-protocol conversation is a stream of packets:

    <4-hex-digit length><payload of length-4 bytes>

A length of exactly 0000 is the flush packet: end of the current
section. hifi encodes and decodes streams of these; lengths below 4 or
above 65520 are protocol violations and rejected loudly.
"""

FLUSH = "0000"
DELIM = "0001"
MAX_PAYLOAD = 65516  # 65520 total - 4 length bytes


class FlushPacket:
    """The flush sentinel - not data, a section boundary."""

    def __repr__(self):
        return "FlushPacket()"


class DelimPacket:
    """The v2 delimiter - section separator in protocol v2."""

    def __repr__(self):
        return "DelimPacket()"


def write_pkt_line(data: bytes) -> bytes:
    """Encode one data packet."""
    if len(data) > MAX_PAYLOAD:
        raise ValueError(f"pkt payload too large: {len(data)} > {MAX_PAYLOAD}")
    return f"{len(data) + 4:04x}".encode() + data


def write_flush() -> bytes:
    return FLUSH.encode()


def read_pkt_line(data: bytes, offset: int):
    """Decode one packet; returns (payload, next_offset) or (FlushPacket, next)."""
    if offset + 4 > len(data):
        raise ValueError("pkt stream truncated in length header")
    length = int(data[offset:offset + 4], 16)
    offset += 4
    if length == 0:
        return FlushPacket(), offset
    if length == 1:
        return DelimPacket(), offset
    if length < 4 or length > 65520:
        raise ValueError(f"invalid pkt length: {length}")
    payload = data[offset:offset + length - 4]
    if len(payload) != length - 4:
        raise ValueError("pkt stream truncated in payload")
    return payload, offset + length - 4


def read_pkt_lines(data: bytes):
    """Yield every packet in a stream: bytes payloads and Flush/Delim sentinels."""
    offset = 0
    while offset < len(data):
        packet, offset = read_pkt_line(data, offset)
        yield packet


def encode_request(lines):
    """Encode a list of lines (bytes) followed by a flush - the standard
    shape of a client request section."""
    out = bytearray()
    for line in lines:
        if not line.endswith(b"\n"):
            line += b"\n"
        out += write_pkt_line(line)
    out += write_flush()
    return bytes(out)