"""hifi checkout — switch branches or detach to a commit.

Porcelain. Moves HEAD (symref to the new branch, or raw oid for --detach),
and writes a HEAD reflog entry for the switch.
"""

from __future__ import annotations

import time

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.refs.head import Head
from hifi.core.refs.reflog import RefLog
from hifi.core.refs.resolver import UnbornBranchError
from hifi.core.objects.signatures import Signature


@register("checkout", "switch branches or detach to a commit", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    target = getattr(args, "target", None)
    detach = getattr(args, "detach", False)
    create = getattr(args, "create", None)
    new_branch = getattr(args, "new_branch", None)

    head = Head(ctx.repo.git_dir)

    # hifi checkout -b <name>
    if new_branch:
        try:
            oid = ctx.resolver.resolve("HEAD").oid
        except UnbornBranchError:
            print("hifi checkout: branch has no commits yet")
            return 1
        from hifi.core.refs.files import LooseRefFile
        from hifi.core.refs.names import RefName
        ref = RefName.branch(new_branch)
        LooseRefFile(ctx.repo.git_dir, ref).write_oid(oid)
        head.attach(new_branch)
        print(f"Switched to new branch '{new_branch}'")
        return 0

    if not target:
        print("hifi checkout: a target is required")
        return 2

    resolved = ctx.resolver.resolve(target)

    if detach or resolved.ref is None:
        head.detach(resolved.oid)
        print(f"HEAD is now at {resolved.oid[:7]}")
        return 0

    # switching to an existing branch: is it a branch ref?
    if resolved.ref.full.startswith("refs/heads/"):
        head.attach(resolved.ref.short)
        sig = Signature(name="hifi", email="hifi@localhost",
                       timestamp=int(time.time()), tz_offset="+0000")
        RefLog(ctx.repo.git_dir, RefName("HEAD")).append(
            resolved.oid, resolved.oid, sig, f"checkout: moving to {target}"
        )
        print(f"Switched to branch '{resolved.ref.short}'")
        return 0

    print(f"hifi checkout: not a branch: {target}")
    return 1