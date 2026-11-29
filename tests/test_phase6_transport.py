"""Phase 6 tests - pkt-line framing, version parsing, and the pieces
that can be tested without a live server.

The fetch/clone path is exercised against a fake in-repo server in the
next phase's integration tests; here we pin the wire formats.
"""

import pytest

from hifi.core.transport.pktline import (
    DelimPacket,
    FlushPacket,
    encode_request,
    read_pkt_line,
    read_pkt_lines,
    write_flush,
    write_pkt_line,
)
from hifi.core.version import parse_version
from hifi.commands.update import UP_TO_DATE_MESSAGE


# ---------- pkt-line ----------

def test_pkt_roundtrip():
    data = write_pkt_line(b"hello world\n")
    payload, offset = read_pkt_line(data, 0)
    assert payload == b"hello world\n"
    assert offset == len(data)


def test_pkt_length_includes_header():
    data = write_pkt_line(b"test\n")  # 5 bytes payload -> 0009
    assert data[:4] == b"0009"


def test_flush_packet():
    stream = write_pkt_line(b"a") + write_flush() + write_pkt_line(b"b")
    packets = list(read_pkt_lines(stream))
    assert isinstance(packets[1], FlushPacket)
    assert packets[0] == b"a"
    assert packets[2] == b"b"


def test_delim_packet():
    stream = b"0001" + write_pkt_line(b"x")
    packets = list(read_pkt_lines(stream))
    assert isinstance(packets[0], DelimPacket)


def test_invalid_lengths_rejected():
    with pytest.raises(ValueError):
        read_pkt_line(b"0003abc", 0)  # length < 4
    with pytest.raises(ValueError):
        read_pkt_line(b"ffffabc", 0)  # length > 65520


def test_oversized_payload_rejected():
    with pytest.raises(ValueError):
        write_pkt_line(b"x" * 70000)


def test_encode_request_ends_with_flush():
    out = encode_request([b"want abc", b"want def"])
    assert out.endswith(b"0000")
    packets = list(read_pkt_lines(out))
    assert packets[0] == b"want abc\n"
    assert packets[1] == b"want def\n"
    assert isinstance(packets[2], FlushPacket)


# ---------- version comparison ----------

def test_version_parsing():
    assert parse_version("0.1.0") < parse_version("0.1.1")
    assert parse_version("v0.2.0") > parse_version("0.1.9")
    assert parse_version("0.1.0-dev") < parse_version("0.1.0")
    assert parse_version("1.0.0") > parse_version("0.99.99")
    assert parse_version("0.1.0") == parse_version("v0.1.0")


# ---------- update message contract ----------

def test_update_message_is_exact():
    assert UP_TO_DATE_MESSAGE == "Ur HIFI is already upto-date"


# ---------- clone URL parsing ----------

def test_dir_name_from_url():
    from hifi.commands.clone import _dir_name_from_url
    from pathlib import Path
    assert _dir_name_from_url("https://hub.example/user/repo") == Path("repo")
    assert _dir_name_from_url("https://hub.example/user/repo.git") == Path("repo")
    assert _dir_name_from_url("https://hub.example/user/repo.hifi") == Path("repo")