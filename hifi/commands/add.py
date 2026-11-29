"""hifi add — stage worktree changes into the index.

Porcelain. For each path: hash the file, store the blob, and record a
fresh stat signature so later status checks skip re-hashing. Directories
are walked recursively; deletions remove the index entry.
"""

from __future__ import annotations

import os
from pathlib import Path

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.hash import compute_id
from hifi.core.index.entry import IndexEntry
from hifi.core.objects.types import ObjectType
from hifi.core.index.statcache import refresh_signature

IGNORED = {".hifi", ".git"}


def _walk(root: Path, base: Path) -> "list[Path]":
    """Yield files under root, relative to base, skipping VCS dirs."""
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED]
        for fname in filenames:
            p = Path(dirpath) / fname
            out.append(p.relative_to(base))
    return sorted(out)


@register("add", "stage changes", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    specs = getattr(args, "paths", None) or []
    if not specs:
        print("hifi add: nothing specified")
        return 2

    worktree = ctx.repo.worktree
    index = ctx.index
    index.load()

    for spec in specs:
        target = (worktree / spec).resolve()
        if not target.exists() and index.has(spec):
            index.remove(spec)
            continue
        if target.is_dir():
            files = _walk(target, worktree)
        else:
            files = [target.relative_to(worktree)]

        for rel in files:
            full = worktree / rel
            data = full.read_bytes()
            oid = ctx.store.write(ObjectType.BLOB, data)
            st = full.stat()
            entry = IndexEntry.from_stat(rel, oid, st)
            index.add(entry)

    index.save()
    return 0