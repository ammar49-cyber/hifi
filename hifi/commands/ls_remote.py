"""hifi ls-remote - list the refs a remote advertises.

Read-only network command. Useful for scripting and for checking a
remote before cloning.
"""

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.transport.http import TransportError, discover_refs


@register("ls-remote", "list refs on a remote", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    url = getattr(args, "url", None)
    if not url:
        print("hifi ls-remote: a URL is required")
        return 2

    try:
        refs = discover_refs(url)
    except TransportError as exc:
        print(f"hifi ls-remote: {exc}")
        return 1

    if not refs:
        print("(no refs)")
        return 0

    for name, oid in refs:
        print(f"{oid}\t{name}")
    return 0