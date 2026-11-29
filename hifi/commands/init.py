"""hifi init — create an empty repository.

Porcelain. Creates the .hifi directory skeleton: HEAD symref to the
default branch, config, objects/, refs/{heads,tags}/, and an empty log
directory. Refuses to touch an existing repository.
"""

from __future__ import annotations

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.repo import Repository


@register("init", "create an empty repository", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    target = getattr(args, "path", None) or ctx.start_dir
    branch = getattr(args, "branch", None) or "main"

    try:
        repo = Repository.init(target, branch=branch)
    except FileExistsError as exc:
        print(f"hifi: {exc}")
        return 1

    print(f"Initialized empty hifi repository in {repo.git_dir}")
    return 0