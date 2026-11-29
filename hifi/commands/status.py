"""hifi status — worktree vs index vs HEAD, the fast way.

Porcelain. Uses stat-cache classification (no hashing unless racy) to
report: staged changes, unstaged modifications, and untracked files.
"""

from __future__ import annotations

import os
from pathlib import Path

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.index.statcache import classify
from hifi.core.refs.resolver import UnbornBranchError
from hifi.core.objects.store import ObjectStore

IGNORED = {".hifi", ".git"}


@register("status", "show worktree status", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    worktree = ctx.repo.worktree
    index = ctx.index
    index_mtime = int((ctx.repo.git_dir / "index").stat().st_mtime) \
        if (ctx.repo.git_dir / "index").is_file() else 0

    parsed = index.load()
    entries = {e.name: e for e in parsed.entries if e.stage == 0}

    try:
        head_oid = ctx.resolver.resolve("HEAD").oid
    except UnbornBranchError:
        head_oid = None

    # classify every staged path
    staged_new, staged_gone, modified = [], [], []
    for name, entry in sorted(entries.items()):
        state = classify(entry, worktree / name, index_mtime)
        if state == "missing":
            staged_gone.append(name)
        elif state == "changed":
            modified.append(name)

    # staged = staged paths whose oid differs from HEAD's tree (or HEAD unborn)
    staged_changed = staged_new
    if head_oid is not None:
        from hifi.core.objects.commits import Commit
        head_tree = Commit.parse(ctx.store.read(head_oid).payload).tree
        head_files = _flatten_tree(ctx.store, head_tree, "")
        staged_changed = [
            n for n, e in sorted(entries.items())
            if head_files.get(n) != e.oid
        ]
        gone_from_head = [
            n for n in head_files if n not in entries
        ]
    else:
        staged_changed = sorted(entries)
        gone_from_head = []

    # untracked: worktree files not in the index
    untracked = []
    for dirpath, dirnames, filenames in os.walk(worktree):
        dirnames[:] = [d for d in dirnames if d not in IGNORED]
        for fname in filenames:
            rel = str((Path(dirpath) / fname).relative_to(worktree))
            if rel not in entries:
                untracked.append(rel)
    untracked.sort()

    # ---- report ----
    branch = "main"
    if head_oid is None:
        print("On unborn branch main")
    else:
        from hifi.core.refs.head import Head
        state = Head(ctx.repo.git_dir).state()
        branch = state.branch or "HEAD"
        print(f"On branch {branch}")

    if not (staged_changed or gone_from_head or modified or staged_gone or untracked):
        print("nothing to do, worktree clean")
        return 0

    if staged_changed or gone_from_head:
        print("\nChanges to be committed:")
        for n in staged_changed:
            print(f"  new:    {n}")
        for n in gone_from_head:
            print(f"  deleted: {n}")

    if modified or staged_gone:
        print("\nChanges not staged:")
        for n in modified:
            print(f"  modified: {n}")
        for n in staged_gone:
            print(f"  deleted:  {n}")

    if untracked:
        print("\nUntracked files:")
        for n in untracked:
            print(f"  {n}")
    return 0


def _flatten_tree(store: ObjectStore, tree_oid: str, prefix: str) -> dict[str, str]:
    """name -> oid for every file under a tree (recursive)."""
    from hifi.core.objects.trees import Tree
    out: dict[str, str] = {}
    tree = Tree.parse(store.read(tree_oid).payload)
    for entry in tree.entries:
        path = f"{prefix}{entry.name}"
        if entry.is_dir:
            out.update(_flatten_tree(store, entry.oid, path + "/"))
        else:
            out[path] = entry.oid
    return out