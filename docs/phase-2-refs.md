# Phase 2 — Refs

Branches, tags, HEAD — Git's "pointers into history" layer.

## What a ref is

A ref is a named pointer to an object id. On disk they are almost embarrassingly simple:

- `.git/refs/heads/main` contains `<oid>\n` — a branch is a one-line file
- `.git/refs/tags/v1.0` same — a lightweight tag is also a one-line file
- `.git/HEAD` contains either `ref: refs/heads/<name>\n` (symbolic ref) or a raw oid

That's it. Everything above refs — branch names, detached HEAD, tag hierarchy —
is convention layered on this one-line-file abstraction.

## Resolution rules (reproduced by hifi)

1. Read HEAD. If it starts with `ref: `, resolve the named ref file.
2. Ref files may themselves point to other refs (peeling, e.g. tag → commit).
3. Ref names are loosely resolved via directories: `refs/heads/feature/a` is a
   file at path `refs/heads/feature/a`. Packed refs hold the rest.
4. An *unborn* HEAD names a branch whose ref file doesn't exist yet — what a
   fresh `git init` gives you before the first commit.

## Packed-refs format

Refs get consolidated into `.git/packed-refs` by `git gc` / `git pack-refs`:

```
# pack-refs with: peeled fully-peeled <oid-of-packer>
<oid> refs/heads/main
<oid> refs/tags/v1.0
^<peeled-oid>          # line starting with '^' = peeled annotated tag
```

Loose refs always shadow packed refs. Writes go to loose; the packed file is
read-only for hifi until Phase 5's gc work.

## Reflog format

`.git/logs/refs/heads/main` — append-only history of ref updates:

```
<old-oid> <new-oid> <sig-name> <email> <unix-ts> <tz>\t<message>\n
```

One entry per line; the message is what the user did (`commit: ...`, `checkout: ...`).
HEAD has its own log at `.git/logs/HEAD`.

## Symref edge cases

- `HEAD` → branch that doesn't exist yet: `status` says unborn branch
- `ORIG_HEAD`, `MERGE_HEAD`, `CHERRY_PICK_HEAD`: transient refs written by
  porcelain — hifi writes them in their phases, not here
- `refs/remotes/*` mirror `refs/heads/*` from remote repos (Phase 6)

## hifi implementation map

| Module | Responsibility |
|--------|----------------|
| `hifi/core/refs/names.py` | ref name validation, normalization, categorization |
| `hifi/core/refs/files.py` | loose ref read/write, atomic update, shadowing |
| `hifi/core/refs/packed.py` | packed-refs parser (read side) |
| `hifi/core/refs/head.py` | HEAD symref handling: resolve, unborn, detach, attach |
| `hifi/core/refs/reflog.py` | reflog append + iterate |
| `hifi/core/refs/resolver.py` | full resolution chain (HEAD → ref → oid, peeling) |
| `hifi/core/refs/__init__.py` | public API: RefDB facade |

## Findings log

- (2026-11-29) Branch files confirmed one-line `<oid>\n` on a scratch repo (e01 evidence).
- (2026-11-29) Fresh-init HEAD is a symref to an *unborn* `refs/heads/main`.
