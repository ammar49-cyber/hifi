"""hifi.core.index — the staging area.

The index is a binary snapshot of the staged worktree state with per-file
stat caching — the layer that makes status checks instant. See
docs/phase-3-index.md for the on-disk specification.

Submodules:
    entry      IndexEntry fields and (de)serialization
    format     header, version negotiation, checksums
    reader     v2/v3/v4 binary parser
    writer     canonical writer with atomic replace
    extensions extension blocks (TREE, REUC, UNTR, ...)
    statcache  stat-signature capture and comparison
    index      Index facade: load/save/add/remove/iterate
"""

from hifi.core.index.entry import IndexEntry
from hifi.core.index.index import Index

__all__ = ["IndexEntry", "Index"]