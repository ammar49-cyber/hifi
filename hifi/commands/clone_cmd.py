"""hifi clone - create a local copy of a remote repository.

Creates the .hifi skeleton, fetches every advertised ref through the
right transport (local path or HTTP), stores the pack, and points
refs/remotes/origin/* at the fetched oids.
"""

from pathlib import Path

from hifi.commands.registry import register
from hifi.core.repo import Repository
from hifi.transport.fetch import Fetcher
from hifi.transport.http import HttpTransport
from hifi.transport.local import LocalTransport


def open_transport(url):
    if url.startswith("http://") or url.startswith("https://"):
        return HttpTransport(url)
    path = url[len("file://"):] if url.startswith("file://") else url
    return LocalTransport(Path(path))


@register("clone", "clone a repository", porcelain=True)
def run(args) -> int:
    url = getattr(args, "url", None)
    if not url:
        print("hifi clone: a repository URL is required")
        return 2

    target = getattr(args, "directory", None)
    if not target:
        tail = url.rstrip("/").split("/")[-1]
        target = tail.removesuffix(".git") or "repo"

    dest = Path(target)
    if dest.exists() and any(dest.iterdir()):
        print(f"hifi clone: destination exists and is not empty: {dest}")
        return 1

    repo = Repository.init(dest, branch="main")
    transport = open_transport(url)
    result = Fetcher(repo.git_dir).fetch(transport, remote_name="origin")

    if not result.fetched_refs:
        print("hifi clone: warning: remote has no refs (empty repository?)")
        print(f"Cloned empty repository to {dest}")
        return 0

    for remote, local, oid in result.fetched_refs:
        if remote in ("refs/heads/main", "refs/heads/master"):
            from hifi.core.refs.files import LooseRefFile
            from hifi.core.refs.names import RefName
            LooseRefFile(repo.git_dir, RefName.branch("main")).write_oid(oid)
            break

    print(f"Cloning into '{dest}'...")
    print(f"remote: {result.object_count} objects received")
    for remote, local, oid in result.fetched_refs:
        print(f" * [{local}] {oid[:12]}... {remote}")
    return 0