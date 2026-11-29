"""hifi rev-parse — resolve names to object ids.

Plumbing + porcelain crossover. Answers 'what oid is this name?' for
branches, tags, HEAD, and full oids; also reports HEAD state.

    hifi rev-parse HEAD          -> oid
    hifi rev-parse main          -> oid
    hifi rev-parse v1.0          -> tag target oid (peeled)
    hifi rev-parse --HEAD-ref    -> current branch name
"""

from __future__ import annotations

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.refs.resolver import UnbornBranchError
from hifi.core.hash import is_valid_hex_oid


@register("rev-parse", "resolve a name to an object id", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    specs = getattr(args, "names", None) or []

    if getattr(args, "head_ref", False):
        from hifi.core.refs.head import Head
        state = Head(ctx.repo.git_dir).state()
        if state.branch:
            print(state.branch)
        return 0

    for spec in specs:
        if is_valid_hex_oid(spec):
            print(spec)
            continue
        try:
            resolved = ctx.resolver.resolve(spec)
        except UnbornBranchError:
            print(f"hifi rev-parse: unborn branch", file=__import__("sys").stderr)
            return 1
        print(resolved.peeled_oid or resolved.oid)
    return 0