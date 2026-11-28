# Phase 0 — Setup & Tooling

Goal: build a repeatable observation workflow for reverse engineering Git, and verify
our tools can see exactly what Git writes on disk.

## Tooling

- Python 3.10+ (stdlib only: `zlib`, `hashlib`, `struct`, `binascii`)
- `git` ≥ 2.30
- `xxd` (hex dumps) or `od -A x -t x1z` as fallback
- Later (optional): build Git from source to add tracing probes

## Scratch repo workflow

Every experiment runs against a throwaway repo under `/tmp` — never inside `hifi` itself:

```bash
SCRATCH=$(mktemp -d)
cd "$SCRATCH" && git init probe
```

Golden rule: **snapshot `.git/` before and after every Git command.** The diff between
snapshots IS the behavior we are reverse engineering.

```bash
find .git -type f | sort > /tmp/before.txt
git add README.md
find .git -type f | sort > /tmp/after.txt
diff /tmp/before.txt /tmp/after.txt
```

## First findings to confirm (via e01, e02)

1. `git init` creates `.git/` with `HEAD` (a symref), `config`, and empty `refs/` — but **no objects**.
2. `git add` writes a **loose blob object** under `.git/objects/xx/yyyy…` (zlib-deflated,
   with header `<type> <size>\0`).
3. `git commit` creates a **tree** object and a **commit** object, and updates `.git/refs/heads/<branch>`.
4. An object's SHA-1 is `sha1(header + payload)` — verifiable in pure Python (e02).
5. `git cat-file -p <sha>` prints the object *payload*; `git cat-file -t <sha>` prints its *type*.

## Hex-dump recipes

```bash
# Raw bytes of HEAD (a symbolic ref)
xxd .git/HEAD

# A loose object is zlib-compressed — inspect it with e02, not raw xxd
xxd .git/objects/$(ls .git/objects | grep -v pack | head -1)/*
```

## Deliverables

- [x] `docs/phase-0-setup.md` (this file)
- [x] `experiments/e01-inspect-fresh-repo.sh` — full repo lifecycle probe
- [x] `experiments/e02-peek-loose-object.py` — loose object decoder + SHA verification
- [x] `experiments/README.md` — experiment log format
- [x] `minigit/` skeleton with first module (`objects.py`: read/write loose blobs)

## Status

Phase 0 complete when all deliverables above exist on `main` and e01/e02 run cleanly.
