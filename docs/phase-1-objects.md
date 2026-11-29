# Phase 1 — The Object Model

Git stores its entire universe in exactly four object types, all content-addressed.
This phase dissects that model and rebuilds it in `hifi/core/objects/`.

## The four object types

| Type | Content | Written by |
|------|---------|-------------|
| blob | raw file bytes (no metadata — no name, no mtime) | `git add`, `hash-object` |
| tree | directory listing: entries of (mode, name, child-oid) | `write-tree` |
| commit | tree-oid, parent-oids, author, committer, message | `commit-tree`, `git commit` |
| tag | object-oid, type, tag name, tagger, message | `tag -a` |

## Loose object format (verified by e02)

A loose object file at `.git/objects/ab/cdef...` is:

```
file bytes = zlib-deflate( header + NUL + payload )
header     = "<type> <decimal-size>"          e.g. "blob 11"
object-id  = sha1( header + NUL + payload )  # SHA-256 in newer repos
```

Facts confirmed by experiment:

1. The object id is the hash of the *stored* form (header included), not just the file content.
2. Payload length must equal the header size — always validate.
3. Blob payload is byte-identical to the worktree file: git stores no path info in blobs.

## Tree format (binary)

```
tree-payload = entry*
entry        = "<octal-mode> <name>" NUL <20-byte child-oid>
modes: 100644 (file), 100755 (executable), 120000 (symlink),
        40000 (dir, note: no leading zero on disk!), 160000 (gitlink/submodule)
```

The directory-mode quirk (40000 not 040000 on disk) is a classic gotcha — encode without
the leading zero, accept both when parsing.

## Commit format (text)

```
tree <oid>
parent <oid>            # 0..n lines
author <name> <email> <unix-ts> <tz>
committer <name> <email> <unix-ts> <tz>
                        # blank line
<message>
```

Timestamps are seconds since epoch plus a timezone offset like `+0530`.

## Tag format (text)

```
object <oid>
type <blob|tree|commit|tag>
tag <name>
tagger <name> <email> <unix-ts> <tz>
                        # blank line
<message>
```

## hifi implementation map

| hifi module | Responsibility |
|-------------|----------------|
| `hifi/core/objects/types.py` | object type enum + validation |
| `hifi/core/objects/encoding.py` | loose encode/decode (zlib + header) |
| `hifi/core/objects/blobs.py` | blob read/write |
| `hifi/core/objects/trees.py` | tree parse/serialize (binary format) |
| `hifi/core/objects/commits.py` | commit parse/serialize |
| `hifi/core/objects/tags.py` | tag parse/serialize |
| `hifi/core/objects/store.py` | object database: loose lookup, exists, iter |
| `hifi/core/objects/id.py` | object id computation (SHA-1 / SHA-256) |
| `hifi/core/objects/signatures.py` | person + timestamp parsing |

## Findings log

- (2026-11-29) Verified blob format and SHA-1 rule with e02 on a scratch repo.
- (2026-11-29) `git init` writes no objects; the first object appears at `git add`.
