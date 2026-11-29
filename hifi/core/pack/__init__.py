"""hifi.core.pack — packfile storage.

Packs group objects into a single delta-compressed file with a companion
fanout index, so large histories stay compact and cheap to move.
See docs/phase-5-packfiles.md for the format specification.
"""

from hifi.core.pack.delta import apply_delta, encode_delta
from hifi.core.pack.idx import PackIndex
from hifi.core.pack.reader import PackReader
from hifi.core.pack.writer import PackWriter

__all__ = ["PackIndex", "PackReader", "PackWriter", "apply_delta", "encode_delta"]