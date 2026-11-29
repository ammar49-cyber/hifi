"""minigit — DEPRECATED shim.

The reimplementation was renamed to `hifi` (an alternative of git).
This shim exists only so early imports keep working until the removal
commit lands. Import `hifi` instead.
"""

import warnings

from hifi.core.hash import compute_id, is_valid_hex_oid  # noqa: F401
from hifi.core.objects.encoding import decode_loose, encode_loose  # noqa: F401
from hifi.core.objects.store import ObjectStore  # noqa: F401

warnings.warn(
    "minigit is deprecated; import hifi instead (removal scheduled after Phase 1)",
    DeprecationWarning,
    stacklevel=2,
)

__version__ = "0.0.1-deprecated"