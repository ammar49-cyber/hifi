"""hifi.core.transport.worktree - materialize a tree into the worktree.

After a fetch, the checked-out tree must become real files: recursive
tree walk, blob writes with the entry's mode (0644 files, 0755
executables, symlinks when the platform supports them).
"""

import os
import stat
from pathlib import Path

from hifi.core.objects.trees import Tree

FILE_MODE = 0o100644
EXEC_MODE = 0o100755
SYMLINK_MODE = 0o120000


def materialize_tree(store, tree_oid: str, worktree: Path) -> int:
    """Write every blob under tree_oid into worktree; returns file count."""
    count = 0
    for path, mode, oid in _walk(store, tree_oid, ""):
        target = worktree / path
        target.parent.mkdir(parents=True, exist_ok=True)

        payload = store.read(oid)[1]

        if mode == SYMLINK_MODE:
            _write_symlink(target, payload)
        elif mode == EXEC_MODE:
            target.write_bytes(payload)
            os.chmod(target, 0o755)
        else:
            target.write_bytes(payload)
        count += 1
    return count


def _walk(store, tree_oid: str, prefix: str):
    """Yield (path, mode, oid) for every file, recursing into subtrees."""
    tree = Tree.parse(store.read(tree_oid)[1])
    for entry in tree.entries:
        path = f"{prefix}{entry.name}"
        if entry.is_dir:
            yield from _walk(store, entry.oid, path + "/")
        else:
            yield path, int(entry.mode, 8), entry.oid


def _write_symlink(target: Path, payload: bytes) -> None:
    dest = payload.decode("utf-8", errors="strict")
    if os.name == "nt" or hasattr(os, "symlink") is False:
        # platforms without symlink support write the destination as
        # a regular file - lossy but never corrupting
        target.write_text(dest)
        return
    try:
        target.symlink_to(dest)
    except OSError:
        target.write_text(dest)


def build_index_from_tree(store, index, tree_oid: str, worktree: Path) -> int:
    """Populate the index for every materialized file so status is clean.

    Uses stat signatures captured after writing, so the first status
    run does not re-hash anything.
    """
    from hifi.core.index.entry import IndexEntry

    parsed = index.load()
    for path, mode, oid in _walk(store, tree_oid, ""):
        full = worktree / path
        if not full.is_file() and mode != SYMLINK_MODE:
            continue
        st = full.stat()
        index.add(IndexEntry.from_stat(path, oid, st))
    index.save()
    return len(parsed.entries)