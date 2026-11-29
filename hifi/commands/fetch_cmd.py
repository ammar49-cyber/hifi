"""hifi fetch - download objects and refs from a remote.

Reads the remote from .hifi/config (origin by default), picks the
transport by URL shape, and updates refs/remotes/<name>/*.
"""

import configparser

from hifi.commands.registry import register
from hifi.commands.clone_cmd import open_transport
from hifi.transport.fetch import Fetcher


@register("fetch", "download objects and refs from a remote", porcelain=True)
def run(args):
    ctx = args.context
    remote = getattr(args, "remote", None) or "origin"

    config = (ctx.repo.git_dir / "config").read_text()
    url = _remote_url(config, remote)
    if url is None:
        print(f"hifi fetch: no remote '{remote}' configured")
        return 1

    transport = open_transport(url)
    result = Fetcher(ctx.repo.git_dir).fetch(transport, remote_name=remote)

    for remote_ref, local_ref, oid in result.fetched_refs:
        print(f" * [{local_ref}] {oid[:12]}... {remote_ref}")
    print(f"{result.object_count} objects received")
    return 0


def _remote_url(config_text, remote):
    parser = configparser.ConfigParser()
    lines = [ln.lstrip("\t") for ln in config_text.splitlines()]
    parser.read_string("\n".join(lines))
    try:
        return parser.get(f'remote "{remote}"', "url")
    except (configparser.NoSectionError, configparser.NoOptionError):
        return None