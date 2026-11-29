"""hifi.core.refs.head — HEAD symbolic ref handling.

Reproduces: .git/HEAD, which is either
  - a symref:   "ref: refs/heads/main\\n"   (attached, or 'unborn' if no ref file yet)
  - a raw oid:  "<oid>\\n"                  (detached HEAD)

Plus the transitions git performs: attach (checkout -b, branch switch),
detach (checkout <commit>), and the unborn-branch state every fresh repo starts in.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hifi.core.fs import atomic_write
from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.names import RefName
from hifi.core.hash import is_valid_hex_oid

SYMREF_PREFIX = "ref: "


@dataclass(frozen=True)
class HeadState:
    """The resolved state of HEAD at a point in time."""

    detached: bool
    branch: str | None       # None when detached
    target_ref: RefName | None  # refs/heads/<branch> when attached
    oid: str | None          # None when attached to an unborn branch


class Head:
    """Read/manipulate .git/HEAD."""

    def __init__(self, git_dir: Path) -> None:
        self.git_dir = Path(git_dir)
        self.path = git_dir / "HEAD"

    # ---------- reads ----------

    def read_symref(self) -> str | None:
        """The ref HEAD points to, or None if detached."""
        text = self.path.read_text().strip()
        if text.startswith(SYMREF_PREFIX):
            return text[len(SYMREF_PREFIX):]
        return None

    def read_oid(self) -> str | None:
        """Raw oid if detached, else None."""
        text = self.path.read_text().strip()
        if text.startswith(SYMREF_PREFIX):
            return None
        if not is_valid_hex_oid(text):
            raise ValueError(f"corrupt HEAD: {text!r}")
        return text

    def state(self) -> HeadState:
        """Full resolution: detached?, branch, and oid if it exists."""
        symref = self.read_symref()
        if symref is not None:
            ref = RefName(symref)
            short = ref.short
            loose = LooseRefFile(self.git_dir, ref)
            return HeadState(
                detached=False,
                branch=short,
                target_ref=ref,
                oid=loose.read_oid(),
            )
        return HeadState(detached=True, branch=None, target_ref=None, oid=self.read_oid())

    def is_unborn(self) -> bool:
        """True when HEAD names a branch that has no commits yet (fresh init)."""
        st = self.state()
        return (not st.detached) and st.oid is None

    # ---------- writes ----------

    def attach(self, branch: str) -> None:
        """Point HEAD at refs/heads/<branch> (git checkout <branch>)."""
        ref = RefName.branch(branch)
        atomic_write(self.path, f"{SYMREF_PREFIX}{ref.full}\n".encode())

    def detach(self, oid: str) -> None:
        """Point HEAD directly at an oid (git checkout <commit>)."""
        if not is_valid_hex_oid(oid):
            raise ValueError(f"not an object id: {oid!r}")
        atomic_write(self.path, (oid + "\n").encode())