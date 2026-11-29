"""Phase 5 tests - varints, deltas, packs, idx, and the multiplexed store.

The invariant under test everywhere: bytes in == bytes out, regardless
of whether the object came from loose storage, a fresh hifi pack, or a
pack written by real git.
"""

import subprocess
import zlib
from pathlib import Path

import pytest

from hifi.core.hash import compute_id, stored_form
from hifi.core.objects.types import ObjectType
from hifi.core.pack.delta import apply_delta, encode_delta
from hifi.core.pack.idx import PackIndex
from hifi.core.pack.reader import PackReader
from hifi.core.pack.store import PackStore
from hifi.core.pack.varint import (
    decode,
    decode_offset,
    decode_type_and_size,
    encode_offset,
    encode_size,
    encode_type_and_size,
)
from hifi.core.pack.writer import DeltaPackWriter, PackWriter


def run_git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


# ---------- varints ----------

def test_size_varint_roundtrip():
    for n in (0, 1, 127, 128, 300, 2**20, 2**28 + 12345):
        encoded = encode_size(n)
        value, offset = decode(encoded, 0)
        assert value == n
        assert offset == len(encoded)


def test_type_and_size_roundtrip():
    for t in (1, 2, 3, 4, 6, 7):
        for size in (0, 15, 16, 4096, 2**15):
            encoded = encode_type_and_size(t, size)
            got_t, got_s, off = decode_type_and_size(encoded, 0)
            assert (got_t, got_s) == (t, size)
            assert off == len(encoded)


def test_offset_varint_roundtrip():
    for d in (1, 127, 128, 300, 2**14 + 7, 2**21 + 99):
        encoded = encode_offset(d)
        value, offset = decode_offset(encoded, 0)
        assert value == d
        assert offset == len(encoded)


def test_type_and_size_matches_git_form():
    # type 3 (blob), size 10 -> first byte 0x3A per the canonical encoding
    assert encode_type_and_size(3, 10) == bytes([0x3A])


# ---------- deltas ----------

def test_delta_roundtrip_simple():
    base = b"the quick brown fox jumps over the lazy dog" * 4
    target = b"the quick brown fox leaps over the lazy dog" * 4
    delta = encode_delta(base, target)
    assert apply_delta(base, delta) == target


def test_delta_identical_and_empty():
    data = b"some content here"
    assert apply_delta(data, encode_delta(data, data)) == data
    assert apply_delta(b"", encode_delta(b"", b"")) == b""
    assert apply_delta(data, encode_delta(b"", data)) == data


def test_delta_size_mismatch_rejected():
    base = b"0123456789"
    delta = encode_delta(base, b"0123456789")
    with pytest.raises(ValueError):
        apply_delta(b"wrong size", delta)


# ---------- pack writer + reader ----------

def _sample_objects():
    return [
        ("ab" * 20, "blob", b"hello hifi\n"),
        ("cd" * 20, "blob", b"hello hifi, again\n"),
        ("ef" * 20, "tree", b"100644 file.txt\x00" + b"\x11" * 20),
    ]


def test_pack_write_read_roundtrip():
    writer = PackWriter()
    for oid, tname, payload in _sample_objects():
        writer.add(oid, tname, payload)
    pack_bytes, idx_bytes = writer.write()

    idx = PackIndex.parse(idx_bytes)
    reader = PackReader(_tmpfile(pack_bytes), idx)

    for oid, tname, payload in _sample_objects():
        got_type, got_payload = reader.read(oid)
        assert got_type.value == tname
        assert got_payload == payload


def test_delta_pack_saves_space_and_reads():
    base = b"line of text\n" * 200
    similar = b"line of text\n" * 199 + b"line of tweak\n"

    writer = DeltaPackWriter()
    writer.add("ab" * 20, "blob", base)
    writer.add("cd" * 20, "blob", similar)
    pack_bytes, idx_bytes = writer.write()

    idx = PackIndex.parse(idx_bytes)
    reader = PackReader(_tmpfile(pack_bytes), idx)

    assert reader.read("ab" * 20)[1] == base
    assert reader.read("cd" * 20)[1] == similar


def test_pack_trailer_checksum_verified():
    writer = PackWriter()
    writer.add("ab" * 20, "blob", b"x")
    pack_bytes, _ = writer.write()

    with pytest.raises(ValueError):
        corrupted = bytearray(pack_bytes)
        corrupted[100] ^= 0xFF
        PackReader(_tmpfile(bytes(corrupted)),
                   PackIndex.parse(writer.write()[1])).read("ab" * 20)


# ---------- idx ----------

def test_idx_fanout_and_lookup():
    entries = [
        (f"{a:02x}" * 20, 100, 0x1234) for a in (5, 50, 200, 128)
    ]
    idx = PackIndex.build(entries, pack_checksum=b"\x00" * 20)
    data = idx.serialize()
    parsed = PackIndex.parse(data)

    assert parsed.find(f"{5:02x}" * 20) == 100
    assert parsed.find(f"{200:02x}" * 20) == 100  # same offsets OK in test
    assert parsed.find("ee" * 20) is None


def test_idx_checksum_is_last_20_bytes():
    entries = [("ab" * 20, 0, 0)]
    data = PackIndex.build(entries, b"\x01" * 20).serialize()
    import hashlib
    assert data[-20:] == hashlib.sha1(data[:-20]).digest()


# ---------- store multiplexing ----------

def test_store_reads_loose_then_pack(tmp_path: Path):
    store = PackStore(tmp_path / "objects")
    oid1 = store.write(ObjectType.BLOB, b"first object")
    oid2 = store.write(ObjectType.BLOB, b"second object")

    assert store.read(oid1)[1] == b"first object"  # loose

    name = store.repack_all()
    assert (tmp_path / "objects" / "pack" / f"{name}.pack").exists()
    assert (tmp_path / "objects" / "pack" / f"{name}.idx").exists()
    assert not store.loose_path(oid1).exists()  # loose gone

    # packed reads still work through the same API
    assert store.read(oid1)[1] == b"first object"
    assert store.read(oid2)[1] == b"second object"
    assert store.has(oid1)

    # new writes go loose again
    oid3 = store.write(ObjectType.BLOB, b"third object")
    assert store.loose_path(oid3).exists()
    assert store.read(oid3)[1] == b"third object"


def test_store_pack_then_write_then_pack(tmp_path: Path):
    store = PackStore(tmp_path / "objects")
    for i in range(5):
        store.write(ObjectType.BLOB, f"object number {i}\n".encode())
    store.repack_all()
    oids = list(store.iter_loose_oids())
    assert oids == []

    oid_late = store.write(ObjectType.BLOB, b"late arrival")
    store.repack_all()

    for i in range(5):
        assert store.has(compute_id("blob", f"object number {i}\n".encode()))
    assert store.has(oid_late)


# ---------- helpers ----------

def _tmpfile(data: bytes) -> Path:
    import tempfile
    p = Path(tempfile.mkstemp(suffix=".pack")[1])
    p.write_bytes(data)
    return p