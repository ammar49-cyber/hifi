"""hifi hash-object — compute an object id, optionally storing the object.

Plumbing. Reads bytes from files or stdin and prints the id the object
would have. --write stores it in the object database. --type selects the
object type (default blob).
"""

from __future__ import annotations

import sys

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.hash import compute_id
from hifi.core.objects.types import ObjectType


@register("hash-object", "compute object id (and optionally store it)")
def run(args) -> int:
    ctx: Context = args.context
    obj_type = ObjectType(getattr(args, "type", "blob") or "blob")
    do_write = getattr(args, "write", False)
    paths = getattr(args, "paths", None) or []

    if paths:
        for path in paths:
            data = open(path, "rb").read()
            oid = compute_id(obj_type.to_header(), data)
            if do_write:
                oid = ctx.store.write(obj_type, data)
            print(oid)
        return 0

    data = sys.stdin.buffer.read()
    oid = compute_id(obj_type.to_header(), data)
    if do_write:
        oid = ctx.store.write(obj_type, data)
    print(oid)
    return 0