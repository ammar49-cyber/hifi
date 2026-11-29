"""hifi.commands.all - imports every command module to trigger registration.

The CLI imports this single module; each command module's register
decorator runs at import time and populates REGISTRY.
"""

from hifi.commands import (  # noqa: F401
    add,
    branch,
    cat_file,
    checkout,
phase-6/transport
    clone,
    clone_cmd,
  main
    commit,
    commit_tree,
    fetch_cmd,
    hash_object,
    hub,
    init,
    log,
    ls_remote,
    pack,
    rev_parse,
    status,
    tag,
phase-6/transport
    update,
    update_cmd,
main
    update_ref,
    write_tree,
)