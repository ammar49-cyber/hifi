"""hifi.core.objects — the object model and object database.

The four object types (blob, tree, commit, tag), their on-disk encodings,
and the store that reads/writes them — all verified against real git by
tests/interop. See docs/phase-1-objects.md for the format specs.
"""

from hifi.core.objects.types import ObjectType
from hifi.core.objects.encoding import decode_loose, encode_loose
from hifi.core.objects.blobs import Blob
from hifi.core.objects.trees import Tree, TreeEntry
from hifi.core.objects.commits import Commit
from hifi.core.objects.tags import Tag
from hifi.core.objects.signatures import Signature
from hifi.core.objects.store import ObjectStore

__all__ = [
    "ObjectType",
    "decode_loose",
    "encode_loose",
    "Blob",
    "Tree",
    "TreeEntry",
    "Commit",
    "Tag",
    "Signature",
    "ObjectStore",
]