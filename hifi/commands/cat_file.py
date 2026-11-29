"""hifi cat-file — inspect objects in the database.

Plumbing. Three forms:
    hifi cat-file -t <object>     print the type
    hifi cat-file -s <object>     print the size
    hifi cat-file -p <object>     print the payload (pretty)
"""

from __future__ import annotations

import sys

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.objects.commits import Commit
from hifi.core.objects.tags import Tag
from hifi.core.objects.trees import Tree


def _print_payload(obj) -> None:
    if obj.type.value == "tree":
        tree = Tree.parse(obj.payload)
        for entry in tree.entries:
            mode = entry.mode if entry.is_dir else entry.mode
            pad = "0" * (6 - len(mode))
            print(f"{pad}{mode} {obj.__class__ and ''}"
                  f"{entry.oid} {'' if entry.is_dir else ''}{entry.name}")
    else:
        sys.stdout.buffer.write(obj.payload)
        if not obj.payload.endswith(b"\n"):
            sys.stdout.buffer.write(b"\n")


@register("cat-file", "inspect an object: type, size, or content")
def run(args) -> int:
    ctx: Context = args.context
    mode = None
    for flag in ("t", "s", "p"):
        if getattr(args, flag, False):
            mode = flag
            break

    if mode is None:
        print("hifi cat-file: one of -t, -s, -p is required")
        return 2

    for spec in getattr(args, "objects", None) or []:
        oid = ctx.resolver.resolve(spec).oid if not _is_hex(spec) else spec
        obj = ctx.store.read(oid)
        if mode == "t":
            print(obj.type.value)
        elif mode == "s":
            print(len(obj.payload))
        else:
            _print_payload(obj)
    return 0


def _is_hex(spec: str) -> bool:
    return len(spec) == 40 and all(c in "0123456789abcdef" for c in spec)