"""hifi hub - the sharing layer (CLI surface; server lands post-0.1.0).

The subcommands are reserved now so scripts depending on them never
break: publish, install, search, info, list, unpublish, whoami.
Until the hub service ships, every subcommand explains exactly that.
"""

from hifi.commands.registry import register

PLANNED = """
planned subcommands:
  hifi hub publish             push this repository to the hub
  hifi hub install <name>      clone a hub repository by short name
  hifi hub search <text>       search published repositories
  hifi hub info <name>         show repository metadata
  hifi hub list                list your published repositories
  hifi hub unpublish <name>    remove a repository from the hub
  hifi hub whoami              verify stored credentials
"""

NOT_READY = "the hifi hub service is not live yet - commands are reserved"


@register("hub", "hifi hub commands (publish, install, search, ...)", porcelain=True)
def run(args) -> int:
    sub = getattr(args, "subcommand", None) or ""
    print(f"hifi hub {sub}".rstrip())
    print(NOT_READY)
    print(PLANNED)
    return 1