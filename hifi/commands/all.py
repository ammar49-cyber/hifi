"""hifi.commands.all - imports every command module to trigger registration.

The CLI imports this single module; each command module's register
decorator runs at import time and populates REGISTRY.
"""

from hifi.commands import (  # noqa: F401
    add,
    branch,
    cat_file,
    checkout,
    clone,
    commit,
    commit_tree,
    hash_object,
    hub,
    init,
    log,
    ls_remote,
    pack,
    rev_parse,
    status,
    tag,
    update,
    update_ref,
    write_tree,
)