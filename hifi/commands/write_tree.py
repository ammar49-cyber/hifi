"""hifi write-tree — build tree objects from the index.

Plumbing. Walks the index entries and materializes the tree hierarchy
they describe, writing every tree object. Prints the root tree oid.
"""

from __future__ import annotations

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.objects.trees import Tree, TreeEntry
from hifi.core.objects.types import ObjectType


@register("write-tree", "build tree objects from the index and print the root oid")
def run(args) -> int:
    ctx: Context = args.context
    parsed = ctx.index.load()

    # group entries by directory; nested dirs handled by recursion below
    by_dir: dict[str, list] = {}
    for entry in parsed.entries:
        parts = entry.name.split("/")
        if len(parts) == 1:
            by_dir.setdefault("", []).append(entry)
        else:
            by_dir.setdefault(parts[0], []).append(entry)

    def build(prefix: str, entries_here: list, dirs_here: dict) -> str:
        tree_entries = []
        for entry in sorted(entries_here, key=lambda e: e.name):
            mode = format(entry.mode, "o")
            if mode.startswith("10"):
                tree_entries.append(TreeEntry(mode=mode, name=entry.name, oid=entry.oid))
            else:
                tree_entries.append(TreeEntry(mode="120000", name=entry.name, oid=entry.oid))

        for dirname, sub_entries in sorted(dirs_here.items()):
            sub_dirs, sub_files = _split(sub_entries)
            sub_oid = build(dirname, sub_files, sub_dirs)
            tree_entries.append(
                TreeEntry(mode="40000", name=dirname, oid=sub_oid)
            )

        tree = Tree(entries=tuple(tree_entries))
        return ctx.store.write(ObjectType.TREE, tree.payload())

    files = by_dir.get("", [])
    dirs = {k: v for k, v in by_dir.items() if k}
    print(build("", files, _regroup(dirs)))
    return 0


def _split(entries):
    """Split entries into (files-at-this-level, grouped-subdirs)."""
    files = [e for e in entries if "/" not in e.name]
    dirs: dict[str, list] = {}
    for e in entries:
        if "/" in e.name:
            head, _, rest = e.name.partition("/")
            renamed = type(e)(
                **{**e.__dict__, "name": rest}
            )
            dirs.setdefault(head, []).append(renamed)
    return files, dirs


def _regroup(by_dir: dict) -> dict[str, list]:
    return by_dir