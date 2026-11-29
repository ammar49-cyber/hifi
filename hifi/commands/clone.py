"""hifi clone - fetch a repository and materialize its default branch.

Porcelain. The full pipeline: discover refs, fetch the pack, write
remote-tracking refs, attach HEAD, materialize the worktree, and build
a clean index. Prints a summary like the ecosystem's tools do.
"""

from pathlib import Path

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.objects.store import ObjectStore
from hifi.core.refs.head import Head
from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.names import RefName
from hifi.core.repo import Repository
from hifi.core.transport.fetch import fetch_refs
from hifi.core.transport.http import TransportError
from hifi.core.transport.worktree import build_index_from_tree, materialize_tree
from hifi.core.objects.commits import Commit
from hifi.core.index.index import Index


@register("clone", "clone a repository", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    url = getattr(args, "url", None)
    if not url:
        print("hifi clone: a URL is required")
        return 2

    directory = getattr(args, "directory", None)
    if directory:
        target = Path(directory)
    else:
        target = _dir_name_from_url(url)

    if target.exists() and any(target.iterdir()):
        print(f"hifi clone: destination exists and is not empty: {target}")
        return 1
    target.mkdir(parents=True, exist_ok=True)

    try:
        repo = Repository.init(target, branch="main")
        result = fetch_refs(url, repo.git_dir)
    except TransportError as exc:
        print(f"hifi clone: {exc}")
        return 1

    head_branch = result["head"] or "main"
    head_oid = result["refs"].get(f"refs/heads/{head_branch}")
    if head_oid is None:
        print("hifi clone: remote has no usable branch head")
        return 1

    # local branch pointing at the same commit + HEAD attached
    LooseRefFile(repo.git_dir, RefName.branch(head_branch)).write_oid(head_oid)
    Head(repo.git_dir).attach(head_branch)

    # materialize the worktree and index
    store = ObjectStore(repo.git_dir)
    commit = Commit.parse(store.read(head_oid).payload)
    count = materialize_tree(store, commit.tree, repo.worktree)
    build_index_from_tree(store, Index(repo.git_dir), commit.tree, repo.worktree)

    print(f"Cloned {url} into {target}")
    print(f"  {count} files, branch {head_branch}")
    return 0


def _dir_name_from_url(url: str) -> Path:
    name = url.rstrip("/").split("/")[-1]
    for suffix in (".git", ".hifi"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
    return Path(name or "repo")