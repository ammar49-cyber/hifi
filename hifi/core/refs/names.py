"""hifi.core.refs.names — ref name rules.

Reproduces: git's refname validation (git-check-ref-format). A ref name may
not contain space, ~, ^, :, ?, *, [, \\, control chars; may not end with
'.' or '.lock'; no component may be '@' or start with '.'; no '..' anywhere.
These rules exist because ref names become file paths — path-safety is the
whole point.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RefCategory(Enum):
    """Where a ref lives in the namespace."""

    BRANCH = "refs/heads/"
    TAG = "refs/tags/"
    REMOTE = "refs/remotes/"
    SPECIAL = "HEAD"  # HEAD, ORIG_HEAD, MERGE_HEAD, ...


@dataclass(frozen=True)
class RefName:
    """A validated full ref name like refs/heads/main."""

    full: str

    def __post_init__(self) -> None:
        if not self.full.startswith("refs/") and self.full != "HEAD":
            raise ValueError(f"ref name must start with refs/ (or be HEAD): {self.full!r}")
        self.validate_short(self.short)

    @property
    def short(self) -> str:
        """The name without its refs/<category>/ prefix (or 'HEAD')."""
        if self.full == "HEAD":
            return "HEAD"
        rest = self.full
        for prefix in ("refs/heads/", "refs/tags/", "refs/remotes/"):
            if rest.startswith(prefix):
                return rest[len(prefix):]
        raise ValueError(f"unknown ref category: {self.full!r}")

    @property
    def category(self) -> RefCategory:
        if self.full == "HEAD":
            return RefCategory.SPECIAL
        if self.full.startswith("refs/heads/"):
            return RefCategory.BRANCH
        if self.full.startswith("refs/tags/"):
            return RefCategory.TAG
        if self.full.startswith("refs/remotes/"):
            return RefCategory.REMOTE
        raise ValueError(f"unknown ref category: {self.full!r}")

    @property
    def relpath(self) -> str:
        """Path of the loose ref file under .git/."""
        return self.full

    @classmethod
    def branch(cls, name: str) -> "RefName":
        return cls(f"refs/heads/{name}")

    @classmethod
    def tag(cls, name: str) -> "RefName":
        return cls(f"refs/tags/{name}")

    @classmethod
    def head(cls) -> "RefName":
        return cls("HEAD")

    # git-check-ref-format rules, applied to the short name per component

    @staticmethod
    def validate_short(name: str) -> None:
        if name == "@":
            raise ValueError("'@' alone is not a valid ref name")
        if name.endswith(".lock") or name.endswith("."):
            raise ValueError(f"ref name may not end with '.' or '.lock': {name!r}")
        if ".." in name or "@{" in name:
            raise ValueError(f"ref name contains forbidden sequence: {name!r}")
        for part in name.split("/"):
            if not part:
                raise ValueError(f"ref name has empty component: {name!r}")
            if part.startswith(".") or part.endswith(".lock"):
                raise ValueError(f"invalid ref component: {part!r}")
            for ch in part:
                if ch in " ~^:?*[\\" or ord(ch) < 32 or ord(ch) == 127:
                    raise ValueError(f"invalid char {ch!r} in ref name: {name!r}")


def is_valid_ref_name(name: str) -> bool:
    try:
        RefName.validate_short(name)
        return True
    except ValueError:
        return False