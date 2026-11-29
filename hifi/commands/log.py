"""hifi log — walk history backwards from a commit.

Porcelain. Follows parent links (first-parent by default, --all walks
every parent) and prints a human-readable entry per commit.
"""

from __future__ import annotations

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.objects.commits import Commit
from hifi.core.refs.resolver import UnbornBranchError


@register("log", "show commit history", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    walk_all = getattr(args, "all", False)
    limit = getattr(args, "max_count", None)

    try:
        start = ctx.resolver.resolve(getattr(args, "rev", None) or "HEAD").oid
    except UnbornBranchError:
        print("hifi log: this branch has no commits yet")
        return 1

    seen: set[str] = set()
    queue = [start]
    printed = 0

    while queue and (limit is None or printed < limit):
        oid = queue.pop(0)
        if oid in seen:
            continue
        seen.add(oid)

        commit = Commit.parse(ctx.store.read(oid).payload)
        _print_commit(oid, commit)
        printed += 1

        queue.extend(commit.parents if walk_all else commit.parents[:1])

    return 0


def _print_commit(oid: str, commit: Commit) -> None:
    print(f"commit {oid}")
    print(f"Author: {commit.author.name} <{commit.author.email}>")
    print(f"Date:   {commit.author.serialize().rsplit(' ', 2)[0]}")
    print()
    for line in commit.message.decode("utf-8", errors="replace").rstrip("\n").split("\n"):
        print(f"    {line}")
    print()