"""hifi.utils — shared helpers layer.

Error types, path/encoding helpers, and process utilities used across
all hifi layers. Nothing here imports from hifi.core or hifi.commands.
"""

from hifi.utils.errors import HifiError, NotARepoError, ObjectFormatError

__all__ = ["HifiError", "NotARepoError", "ObjectFormatError"]