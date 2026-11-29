"""hifi.utils.errors — the hifi error hierarchy.

One root error so CLI dispatch can map any failure to exit codes:
  - NotARepoError  -> "not a repository" (exit 128, like git)
  - ObjectFormatError -> corrupt object / malformed on-disk data (exit 128)
  - usage errors     -> exit 129
All low-level format errors raised in hifi.core are re-raised through here
at the boundary, keeping core stdlib-clean.
"""

from __future__ import annotations


class HifiError(Exception):
    """Root of all hifi errors; carries a git-compatible exit code."""

    exit_code = 1

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotARepoError(HifiError):
    exit_code = 128


class ObjectFormatError(HifiError):
    exit_code = 128


class UsageError(HifiError):
    exit_code = 129


class AmbiguousOidError(HifiError):
    """A short oid matched more than one object."""
    exit_code = 128