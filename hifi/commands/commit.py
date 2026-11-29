"""hifi commit — record staged changes as a commit.

Porcelain. Builds trees from the index (write-tree), creates the commit
object (commit-tree), moves HEAD's branch to it, and appends the reflog.
The index's TREE extension is refreshed so the next write-tree is fast.
"""

from __future__ import annotations

import time

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.objects.commits import Commit
from hifi.core.objects.signatures import Signature
from hifi.core.objects.types import ObjectType
from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.head import Head
from hifi.core.refs.reflog import RefLog
from hifi.core.refs.resolver import UnbornBranchError
from hifi.commands.write_tree import run as write_tree


def _identity(args) -> Signature:
    return Signature(
        name=getattr(args, "author_name", None) or "hifi",
        email=getattr(args, "author_email", None) or "hifi@localhost",
        timestamp=int(time.time()),
        tz_offset="+0000",
    )


@register("commit", "record staged changes", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    message = getattr(args, "message", None)
    if not message:
        print("hifi commit: a message is required (-m)")
        return 2

    # 1. build trees from the index
    tree_args = _Namespace(context=ctx)
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        write_tree(tree_args)
    tree_oid = buf.getvalue().strip()

    # 2. find the parent: HEAD's current commit, if any
    head = Head(ctx.repo.git_dir)
    parent = None
    try:
        parent = ctx.resolver.resolve("HEAD").oid
    except UnbornBranchError:
        parent = None

    sig = _identity(args)
    commit = Commit(
        tree=tree_oid,
        parents=[parent] if parent else [],
        author=sig,
        committer=sig,
        message=message.encode() + b"\n" if not message.endswith("\n") else message.encode(),
    )
    commit_oid = ctx.store.write(ObjectType.COMMIT, commit.payload())

    # 3. move the branch ref (or detach point) and log it
    state = head.state()
    old_oid = state.oid or "0" * 40
    if state.detached:
        head.detach(commit_oid)
        ref_for_log = None
    else:
        ref = state.target_ref
        LooseRefFile(ctx.repo.git_dir, ref).write_oid(commit_oid)
        ref_for_log = ref

    if ref_for_log is not None:
        RefLog(ctx.repo.git_dir, ref_for_log).append(
            old_oid, commit_oid, sig, f"commit: {message.splitlines()[0]}"
        )

    branch_display = state.branch if not state.detached else "HEAD"
    first = " [main]" if not parent else ""
    print(f"{branch_display}{first} {commit_oid[:7]} {message.splitlines()[0]}")
    return 0


class _Namespace:
    """Minimal attribute bag compatible with write_tree's expectations."""
    def __init__(self, context: Context) -> None:
        self.context = context