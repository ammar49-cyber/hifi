# Phase 4 — Commands

The command layer: every porcelain and plumbing verb over the Phase 1–3
storage stack, plus the hand-rolled CLI.

## Architecture

```
hifi/cli/        hand-rolled argv parser, per-command flag tables, dispatch
hifi/commands/  registry + context + one module per command
hifi/__main__.py console entry (python -m hifi)
```

Rules enforced by design:

- Commands never parse argv; the CLI hands them an Args attribute bag.
- Commands never import each other (except `commit` reusing `write-tree`'s
  runner via its registry function — one explicit seam).
- `Context` is lazy: `init` pays no repo-discovery cost; storage layers
  are constructed on first use.

## Command set

### Porcelain
| Command | Behavior |
|---------|----------|
| `init` | create the .hifi skeleton; refuse if it exists |
| `add` | walk paths, hash blobs, store, refresh stat signatures |
| `commit` | write-tree → commit-tree → move branch ref → reflog |
| `status` | stat-cache classification (no hashing unless racy) |
| `log` | walk parents from HEAD (or a rev), `--all`, `-n` |
| `branch` | list / create (with reflog) / `-d` delete |
| `tag` | list / lightweight / `-a` annotated |
| `checkout` | branch switch, `-b` create-and-switch, `--detach` |
| `rev-parse` | name → oid resolution; `--HEAD-ref` prints the branch |

### Plumbing
| Command | Behavior |
|---------|----------|
| `hash-object` | id from file/stdin; `-w` stores; `-t` selects type |
| `cat-file` | `-t` type, `-s` size, `-p` payload |
| `write-tree` | index → tree hierarchy, prints root oid |
| `commit-tree` | tree + parents + message → commit oid |
| `update-ref` | move a ref atomically, always writes a reflog line |

## Repository directory name

hifi uses `.hifi/` as its control directory. (`Repository.discover`
still recognizes gitfile-style indirection for compatibility work.)

## Exit codes (match git conventions)

| Code | Meaning |
|------|---------|
| 0 | success |
| 1 | command-level failure (bad ref, unborn branch for some verbs) |
| 2 | usage error on arguments |
| 128 | not a repository / fatal storage error |
| 129 | usage error before dispatch |

## What's next (Phase 5)

`write-tree`'s flat-directory handling gets its stress tests in Phase 5's
packfile work, where deep trees exercise the object store harder. The
`commit` command's TREE-extension refresh lands with the same phase.

## Findings log

- (2026-11-29) First full porcelain loop verified end-to-end:
  init → add → commit → log → status on a scratch repo.
