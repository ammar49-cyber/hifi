# Phase 5 - Packfiles

Packs group many objects into one file with delta compression, so large
histories stay small and network transfer moves bytes, not files.

## Pack file format (.pack)

Header: PACK magic, u32 version=2, u32 object-count.

Each object entry starts with a type-and-size varint: bits 6-4 hold the
type (1..7); low 4 bits are the low size bits; each continuation bit
adds 7 more bits. Types: 1 commit, 2 tree, 3 blob, 4 tag,
6 OFS_DELTA (offset-delta), 7 REF_DELTA (base-by-oid).

Base object: zlib-deflated stored form, exactly like loose objects.
OFS_DELTA: negative offset varint to its base entry, then a delta stream.
REF_DELTA: 20-byte base oid, then a delta stream.

Trailer: SHA-1 of everything above it.

## Delta format (the delta stream)

source-size varint, target-size varint, then instructions:

- copy (op and 0x80): offset/size bytes selected by op bits 0..3;
  absent offset bytes default 0, absent size bytes default 1
- insert (op and 0x7F): op literal bytes follow
- op == 0: reserved, invalid

Copy ops read base[offset:offset+size]; inserts append literal bytes.
Deltas apply forward only; chains are depth-limited (default 50) to keep
reads fast.

## Index file format (.idx)

v2 layout (big-endian throughout):

1. magic ff 74 4f 63, u32 version=2
2. 256 u32 fanout entries; entry[255] is total object count
3. N times 20-byte sorted oids
4. N u32 CRC32 of each packed entry
5. N u32 offsets (high bit set means index into the large-offset table)
6. large-offset table: u64 entries
7. pack checksum (20 bytes), then idx checksum (20 bytes)

Lookup: fanout bucket by first oid byte, binary search inside.

## hifi implementation map

- hifi/core/pack/varint.py    git-style varints (size, offset, delta)
- hifi/core/pack/delta.py     delta encode/apply
- hifi/core/pack/reader.py    pack parser
- hifi/core/pack/idx.py       idx v2 reader with fanout search
- hifi/core/pack/writer.py    pack builder with delta selection
- hifi/core/pack/store.py     multiplexed store: loose + packs

## Findings log

- (2026-11-29) Delta copy-op absent offset bytes default 0, absent size
  bytes default 1; a zero op byte is invalid.
- (2026-11-29) idx v2 CRCs cover the packed entry bytes including the
  type-size varint.
