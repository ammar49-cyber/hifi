# Phase 3 — The Index (staging area)

The index is the heart of hifi's speed: a binary snapshot of the staged
worktree state, with per-file stat data so status checks skip hashing
unchanged files.

## Why an index exists

Committing directly from the worktree would require walking every file,
hashing it, and building a tree — every time. The index caches that work:
after `add`, the entry holds the oid plus the file's stat signature. A later
`status` only needs to `stat()` each file and compare — no hashing unless
size/mtime changed.

## Binary format of `.hifi/index` (v2)

```
header  = "DIRC" <u32 version=2> <u32 entry-count>
entry   = <u32 ctime-sec> <u32 ctime-nsec> <u32 mtime-sec> <u32 mtime-nsec>
          <u32 dev> <u32 ino> <u32 mode> <u32 uid> <u32 gid>
          <u32 size> <20-byte oid>
          <u16 flags>          # stage (2 bits) + name length (12 bits)
          <name bytes> <1-8 NUL padding>   # pads entry to multiple of 8
```

### v3 extensions

- Extended flag word (`u16` extra flags) — reserved; hifi preserves it on round-trip.
- "EXTENDED" flag bit set in the base flags word signals its presence.

### v4 (sparse + prefix compression)

- Entry names are path-compressed against the previous entry (shared prefix length varint).
- Enabled via `core.untrackedCache` / `index.version` in config. hifi reads v4;
  writing starts at v2 and moves to v4 with packfile work (Phase 5).

### Trailing extensions

After the entries, optional tagged blocks:

```
<4-byte signature> <u32 size> <payload>
```

| Signature | Contents |
|-----------|----------|
| TREE | cached tree nodes (speeds up write-tree) |
| REUC | resolve-undo cache (post-merge recovery) |
| UNTR | untracked cache |
| FSMN | filesystem monitor cache |
| EOIE | end-of-index (offset + checksum) |

hifi preserves unknown extensions byte-for-byte on rewrite.

### Checksum

The file ends with a 20-byte SHA-1 over everything before it. A mismatch
means the index is corrupt — hifi refuses to load it rather than guess.

## Stage numbers

The 2-bit stage field in flags: 0 = normal, 1–3 = in-progress conflict
stages (base, ours, theirs). Merge support arrives in a later phase; the
format supports it from day one.

## hifi implementation map

| Module | Responsibility |
|--------|----------------|
| `hifi/core/index/entry.py` | IndexEntry: fields, (de)serialization, padding math |
| `hifi/core/index/format.py` | header, version negotiation, checksums |
| `hifi/core/index/reader.py` | v2/v3/v4 binary parser |
| `hifi/core/index/writer.py` | canonical v2/v3 writer with atomic replace |
| `hifi/core/index/extensions.py` | extension blocks: parse, preserve, serialize |
| `hifi/core/index/statcache.py` | stat-signature capture and comparison |
| `hifi/core/index/index.py` | Index facade: load/save, add/remove/iterate |

## Findings log

- (2026-11-29) Entry padding rule: entries padded with NUL to a multiple of 8
  bytes, minimum one NUL after the name.
- (2026-11-29) Checksum covers the entire file body; writers must compute it last.
