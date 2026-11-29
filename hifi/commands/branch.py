"""hifi branch — list, create, or delete branches.

Porcelain. Lists all branch refs (marking the current one), creates a
branch at a commit with a reflog entry, or deletes one.
"""

from __future__ import annotations

import time

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.names import RefName
from hifi.core.refs.reflog import RefLog
from hifi.core.refs.resolver import UnbornBranchError
from hifi.core.objects.signatures import Signature


@register("branch", "list, create, or delete branches", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    delete = getattr(args, "delete", False)
    name = getattr(args, "name", None)

    # ---- delete mode ----
    if delete:
        if not name:
            print("hifi branch: -d needs a branch name")
            return 2
        ref = RefName.branch(name)
        loose = LooseRefFile(ctx.repo.git_dir, ref)
        if not loose.delete():
            print(f"hifi branch: branch not found: {name}")
            return 1
        return 0

    # ---- create mode ----
    if name:
        start = getattr(args, "start", None) or "HEAD"
        try:
            oid = ctx.resolver.resolve(start).oid
        except UnbornBranchError:
            print(f"hifi branch: not a valid commit: {start}")
            return 1
        ref = RefName.branch(name)
        LooseRefFile(ctx.repo.git_dir, ref).write_oid(oid)
        sig = Signature(name="hifi", email="hifi@localhost",
                       timestamp=int(time.time()), tz_offset="+0000")
        RefLog(ctx.repo.git_dir, ref).append(
            "0" * 40, oid, sig, f"branch: created from {start}"
        )
        return 0

    # ---- list mode ----
    from hifi.core.refs.head import Head
    head = Head(ctx.repo.git_dir)
    state = head.state()
    current = state.branch

    for name in sorted(ctx.resolver.branches()):
        marker = "*" if name == current else " "
        print(f"{marker} {name}")
    return 0