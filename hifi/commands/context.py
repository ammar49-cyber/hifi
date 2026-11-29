"""hifi.commands.context — the shared context passed to every command.

A Context bundles everything a command needs: the discovered repository,
its object store, ref resolver, and index — lazily, so `hifi init` (which
creates a repo rather than finding one) pays no discovery cost.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hifi.core.index.index import Index
from hifi.core.objects.store import ObjectStore
from hifi.core.refs.resolver import RefResolver
from hifi.core.repo import NoRepoError, Repository


@dataclass
class Context:
    """Everything a command needs, built on demand."""

    start_dir: Path
    _repo: Repository | None = None
    _store: ObjectStore | None = None
    _resolver: RefResolver | None = None
    _index: Index | None = None

    # ---------- lazy accessors ----------

    @property
    def repo(self) -> Repository:
        if self._repo is None:
            self._repo = Repository.discover(self.start_dir)
        return self._repo

    def try_repo(self) -> Repository | None:
        """Like repo, but returns None instead of raising NoRepoError."""
        try:
            return self.repo
        except NoRepoError:
            return None

    @property
    def store(self) -> ObjectStore:
        if self._store is None:
            self._store = ObjectStore(self.repo.git_dir)
        return self._store

    @property
    def resolver(self) -> RefResolver:
        if self._resolver is None:
            self._resolver = RefResolver(self.repo.git_dir, self.store)
        return self._resolver

    @property
    def index(self) -> Index:
        if self._index is None:
            self._index = Index(self.repo.git_dir)
        return self._index

    # ---------- construction ----------

    @classmethod
    def from_cwd(cls) -> "Context":
        return cls(start_dir=Path.cwd())