"""hifi.commands.all - imports every command module to trigger registration.

Exactly one module registers each command name; the registry rejects
duplicates."""

from hifi.commands import (  # noqa: F401
    add,
    branch,
    cat_file,
    checkout,
    clone,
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
    update,
    update_ref,
    write_tree,
)