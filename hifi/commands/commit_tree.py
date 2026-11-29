"""hifi commit-tree — create a commit object from a tree.

Plumbing. Takes a tree oid (plus zero or more -p parents), author and
committer identity, and a message; writes the commit object and prints
its oid. This is the lowest level of history creation.
"""

from __future__ import annotations

import sys
import time

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.objects.commits import Commit
from hifi.core.objects.signatures import Signature
from hifi.core.objects.types import ObjectType
from hifi.core.hash import is_valid_hex_oid


def _now_signature(name: str, email: str) -> Signature:
    return Signature(
        name=name, email=email,
        timestamp=int(time.time()), tz_offset="+0000",
    )


@register("commit-tree", "create a commit object from a tree")
def run(args) -> int:
    ctx: Context = args.context
    tree = getattr(args, "tree", None)
    if not tree or not is_valid_hex_oid(tree):
        print("hifi commit-tree: a valid tree oid is required")
        return 2

    parents = [p for p in (getattr(args, "parents", None) or []) if p]
    for p in parents:
        if not is_valid_hex_oid(p):
            print(f"hifi commit-tree: bad parent oid: {p}")
            return 2

    message = getattr(args, "message", None)
    if message is None:
        message = sys.stdin.read()

    author_name = getattr(args, "author_name", None) or "hifi"
    author_email = getattr(args, "author_email", None) or "hifi@localhost"

    sig = _now_signature(author_name, author_email)
    commit = Commit(
        tree=tree,
        parents=parents,
        author=sig,
        committer=sig,
        message=message.encode() if isinstance(message, str) else message,
    )
    oid = ctx.store.write(ObjectType.COMMIT, commit.payload())
    print(oid)
    return 0