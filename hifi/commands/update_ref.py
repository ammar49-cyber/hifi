"""hifi update-ref — create or move a ref, with reflog entry.

Plumbing. The only sanctioned way to move refs. Accepts a full ref name
or HEAD shortcut; writes the loose ref atomically and appends a reflog
line, so history of pointer movement is never lost.
"""

from __future__ import annotations

import time

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.names import RefName
from hifi.core.refs.reflog import RefLog
from hifi.core.objects.signatures import Signature
from hifi.core.hash import is_valid_hex_oid


@register("update-ref", "update a ref to point at an object")
def run(args) -> int:
    ctx: Context = args.context
    ref = getattr(args, "ref", None)
    new_oid = getattr(args, "oid", None)
    if not ref or not new_oid:
        print("hifi update-ref: <ref> <oid> required")
        return 2
    if not is_valid_hex_oid(new_oid):
        print(f"hifi update-ref: not an object id: {new_oid}")
        return 2

    if ref == "HEAD":
        state = ctx.repo.head_state() if hasattr(ctx.repo, "head_state") else None
        from hifi.core.refs.head import Head
        head = Head(ctx.repo.git_dir)
        state = head.state()
        if state.detached:
            head.detach(new_oid)
            print(new_oid)
            return 0
        full = state.target_ref
    elif ref.startswith("refs/"):
        full = RefName(ref)
    else:
        full = RefName.branch(ref)

    loose = LooseRefFile(ctx.repo.git_dir, full)
    old_oid = loose.read_oid() or "0" * 40
    loose.write_oid(new_oid)

    sig = Signature(name="hifi", email="hifi@localhost",
                    timestamp=int(time.time()), tz_offset="+0000")
    RefLog(ctx.repo.git_dir, full).append(
        old_oid, new_oid, sig, f"update-ref: {ref}"
    )
    print(new_oid)
    return 0