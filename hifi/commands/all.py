"""hifi.commands.all - imports every command module to trigger registration.

The CLI imports this single module; each command module's register
decorator runs at import time and populates REGISTRY.
"""

from hifi.commands import (  # noqa: F401
    add,
    branch,
    cat_file,
    checkout,
    commit,
    commit_tree,
    hash_object,
    init,
    log,
    pack,
    rev_parse,
    status,
    tag,
    update_ref,
    write_tree,
)