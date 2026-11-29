"""hifi.core.refs — the ref database.

Branches, tags, HEAD symrefs, packed-refs, and reflogs — reproducing how
git stores and resolves every named pointer in the object model.
See docs/phase-2-refs.md for the format specs this implements.
"""

from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.head import Head
from hifi.core.refs.names import RefName, is_valid_ref_name
from hifi.core.refs.packed import PackedRefs
from hifi.core.refs.reflog import RefLog, reflog_path_for
from hifi.core.refs.resolver import RefResolver

__all__ = [
    "LooseRefFile",
    "Head",
    "RefName",
    "is_valid_ref_name",
    "PackedRefs",
    "RefLog",
    "reflog_path_for",
    "RefResolver",
]