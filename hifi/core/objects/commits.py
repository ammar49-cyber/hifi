"""hifi.core.objects.commits — commit objects.

Reproduces: git's commit object format (docs/phase-1-objects.md):

    tree <oid>
    parent <oid>              # zero or more lines
    author <sig>
    committer <sig>
    [gpgsig -----BEGIN...]    # optional header block (preserved verbatim)
    <blank>
    <message>

Header lines are 'key value' pairs until the first blank line; the rest is
the message. Unknown headers must be preserved on round-trip, not dropped.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from hifi.core.objects.signatures import Signature
from hifi.core.objects.types import ObjectType


@dataclass
class Commit:
    """A commit: tree pointer, parents, author, committer, message."""

    tree: str
    parents: list[str]
    author: Signature
    committer: Signature
    message: bytes
    extra_headers: list[tuple[str, str]] = field(default_factory=list)

    @property
    def type(self) -> ObjectType:
        return ObjectType.COMMIT

    def payload(self) -> bytes:
        lines: list[str] = [f"tree {self.tree}"]
        lines += [f"parent {p}" for p in self.parents]
        lines.append(f"author {self.author.serialize()}")
        lines.append(f"committer {self.committer.serialize()}")
        for key, value in self.extra_headers:
            if "\n" in value:
                # multi-line headers (e.g. gpgsig) indent continuation lines
                indented = value.replace("\n", "\n ")
                lines.append(f"{key} {indented}")
            else:
                lines.append(f"{key} {value}")
        out = ("\n".join(lines) + "\n").encode() + b"\n" + self.message
        if not self.message.endswith(b"\n"):
            out += b"\n"
        return out

    @classmethod
    def parse(cls, payload: bytes) -> "Commit":
        try:
            head, message = payload.split(b"\n\n", 1)
        except ValueError:
            raise ValueError("commit object has no blank line separating headers") from None

        tree = None
        parents: list[str] = []
        author = None
        committer = None
        extra: list[tuple[str, str]] = []

        lines = head.decode("utf-8", errors="strict").split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            key, _, value = line.partition(" ")
            if key == "tree":
                tree = value
            elif key == "parent":
                parents.append(value)
            elif key == "author":
                author = Signature.parse(value)
            elif key == "committer":
                committer = Signature.parse(value)
            else:
                # continuation lines of multi-line headers start with a space
                while i + 1 < len(lines) and lines[i + 1].startswith(" "):
                    i += 1
                    value += "\n" + lines[i][1:]
                extra.append((key, value))
            i += 1

        if tree is None or author is None or committer is None:
            raise ValueError("commit missing required tree/author/committer header")

        return cls(
            tree=tree,
            parents=parents,
            author=author,
            committer=committer,
            message=message,
            extra_headers=extra,
        )