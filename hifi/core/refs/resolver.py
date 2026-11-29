"""hifi.core.refs.resolver — the full ref resolution chain.

Reproduces: how git turns any ref-ish input into a concrete object id:

    HEAD -> refs/heads/main -> <oid>          (attached)
    HEAD -> (unborn) -> error                (fresh init)
    refs/tags/v1.0 -> tag object -> commit    (peeling, one or more hops)
    <short-oid> -> object lookup             (abbreviation, Phase 4 polish)

Loose refs shadow packed refs at every step.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hifi.core.refs.files import LooseRefFile, list_loose_refs
from hifi.core.refs.head import Head, HeadState
from hifi.core.refs.names import RefName
from hifi.core.refs.packed import PackedRefs
from hifi.core.objects.types import ObjectType


class UnbornBranchError(Exception):
    """HEAD points at a branch with no commits yet (like git's vague fatal)."""

    def __init__(self, branch: str) -> None:
        super().__init__(f"branch '{branch}' has no commits yet")
        self.branch = branch


class UnknownRefError(Exception):
    def __init__(self, name: str) -> None:
        super().__init__(f"unknown ref: {name!r}")
        self.name = name


@dataclass
class ResolvedRef:
    """End-to-end resolution result."""

    name: str        # the input name as given
    ref: RefName | None  # full ref name if a ref (not HEAD-detached) resolved
    oid: str
    peeled_oid: str | None = None  # set when an annotated tag was peeled


class RefResolver:
    """The one-stop resolution service used by every command."""

    def __init__(self, git_dir: Path, object_store) -> None:
        self.git_dir = Path(git_dir)
        self.head = Head(git_dir)
        self.packed = PackedRefs(git_dir)
        self._objects = object_store  # ObjectStore; used for peeling only

    # ---------- single ref reads ----------

    def ref_oid(self, ref: RefName) -> str | None:
        """Loose-first, packed-fallback lookup; None when the ref doesn't exist."""
        loose = LooseRefFile(self.git_dir, ref)
        oid = loose.read_oid()
        if oid is not None:
            return oid
        packed_entry = self.packed.get(ref.full)
        return packed_entry.oid if packed_entry else None

    # ---------- full chains ----------

    def resolve(self, name: str) -> ResolvedRef:
        """Resolve any ref-ish name: HEAD, branch, tag, full ref, or raw oid."""
        if name == "HEAD":
            return self._resolve_head()

        for candidate in (
            RefName(f"refs/heads/{name}") if "/" not in name else None,
            RefName(f"refs/tags/{name}") if "/" not in name else None,
        ):
            if candidate is None:
                continue
            oid = self.ref_oid(candidate)
            if oid is not None:
                peeled = self._peel_to_commit(oid)
                return ResolvedRef(name=name, ref=candidate, oid=oid, peeled_oid=peeled)

        if name.startswith("refs/"):
            ref = RefName(name)
            oid = self.ref_oid(ref)
            if oid is not None:
                return ResolvedRef(
                    name=name, ref=ref, oid=oid, peeled_oid=self._peel_to_commit(oid)
                )

        raise UnknownRefError(name)

    def _resolve_head(self) -> ResolvedRef:
        st: HeadState = self.head.state()
        if st.detached:
            return ResolvedRef(name="HEAD", ref=None, oid=st.oid)
        if st.oid is None:
            raise UnbornBranchError(st.branch)
        return ResolvedRef(name="HEAD", ref=st.target_ref, oid=st.oid)

    # ---------- enumeration ----------

    def all_refs(self, prefix: str = "refs/") -> "list[ResolvedRef]":
        """Every ref (loose + packed deduped, loose wins), sorted."""
        merged: dict[str, str] = {}

        for entry in self.packed.all():
            merged[entry.ref.full] = entry.oid

        for ref in list_loose_refs(self.git_dir, prefix):
            oid = LooseRefFile(self.git_dir, ref).read_oid()
            if oid is not None:
                merged[ref.full] = oid

        out = []
        for full, oid in sorted(merged.items()):
            out.append(
                ResolvedRef(name=full, ref=RefName(full), oid=oid)
            )
        return out

    def branches(self) -> "list[str]":
        return [r.ref.short for r in self.all_refs("refs/heads/")]

    # ---------- peeling ----------

    def _peel_to_commit(self, oid: str) -> str | None:
        """Follow tag objects until a non-tag; returns the commit oid if peeled."""
        current = oid
        hops = 0
        while hops < 10:  # cycle guard — git allows only shallow tag chains
            obj = self._objects.read(current)
            if obj.type is not ObjectType.TAG:
                return current if hops > 0 else None
            # tag objects point at their target in the first header line
            first_line = obj.payload.split(b"\\n", 1)[0]
            target = first_line.split(b" ")[1].decode()
            current = target
            hops += 1
        raise ValueError(f"tag chain too deep at {oid}")