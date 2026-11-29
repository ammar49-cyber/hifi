"""hifi.core.repo — repository discovery and .git layout.

Reproduces: how git finds a repo — walk up from cwd until a .git directory
(or gitfile) appears — and the canonical .git skeleton created by git init:

    .git/
      HEAD              "ref: refs/heads/<branch>\n"  (symref, unborn)
      config            ini-style config, core.repositoryformatversion=0
      objects/          object database (loose fan-out + pack/)
      refs/heads/       branches
      refs/tags/        tags

Worktree/gitfile indirection (.git as a FILE containing "gitdir: <path>")
is supported on read; bare repos are Phase 2+ scope.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

GIT_DIR_NAME = ".git"
HEAD_DEFAULT_BRANCH = "main"
CONFIG_TEMPLATE = """\
[core]
\trepositoryformatversion = 0
\tfilemode = true
\tbare = false
\tlogallrefupdates = true
"""


class NoRepoError(Exception):
    """Raised when no repository is found above the start directory."""

    def __init__(self, start: Path) -> None:
        super().__init__(f"not a hifi/git repository (or any parent): {start}")
        self.start = start


@dataclass(frozen=True)
class Repository:
    """A discovered repository: worktree root plus its .git directory."""

    worktree: Path
    git_dir: Path
    is_gitfile: bool = False
    bare: bool = False

    @property
    def objects_dir(self) -> Path:
        return self.git_dir / "objects"

    @property
    def refs_dir(self) -> Path:
        return self.git_dir / "refs"

    @property
    def head_path(self) -> Path:
        return self.git_dir / "HEAD"

    # ---------- discovery ----------

    @classmethod
    def discover(cls, start: Path | None = None) -> "Repository":
        """Find the repo containing `start` (default: cwd). Raises NoRepoError."""
        path = (Path(start) if start else Path.cwd()).resolve()
        for candidate in (path, *path.parents):
            gitdir = candidate / GIT_DIR_NAME
            if gitdir.is_dir():
                return cls(worktree=candidate, git_dir=gitdir)
            if gitdir.is_file():
                target = _read_gitfile(gitdir)
                return cls(worktree=candidate, git_dir=target, is_gitfile=True)
        raise NoRepoError(path)

    # ---------- init ----------

    @classmethod
    def init(cls, path: Path | None = None, branch: str = HEAD_DEFAULT_BRANCH) -> "Repository":
        """Create a fresh repository skeleton — mirrors git init byte-for-byte
        where observable: HEAD symref, config, objects/, refs/{heads,tags}/."""
        root = Path(path) if path else Path.cwd()
        git_dir = root / GIT_DIR_NAME
        if git_dir.exists():
            raise FileExistsError(f"repository already exists: {root}")

        (git_dir / "objects").mkdir(parents=True)
        (git_dir / "refs" / "heads").mkdir(parents=True)
        (git_dir / "refs" / "tags").mkdir(parents=True)
        (git_dir / "HEAD").write_text(f"ref: refs/heads/{branch}\n")
        (git_dir / "config").write_text(CONFIG_TEMPLATE)
        return cls(worktree=root, git_dir=git_dir)


def _read_gitfile(gitfile: Path) -> Path:
    """Parse a .git gitfile: 'gitdir: <path>' — links worktree to real gitdir."""
    text = gitfile.read_text().strip()
    prefix = "gitdir:"
    if not text.startswith(prefix):
        raise ValueError(f"malformed gitfile (missing 'gitdir:'): {gitfile}")
    target = Path(text[len(prefix):].strip())
    if not target.is_absolute():
        target = (gitfile.parent / target).resolve()
    return target