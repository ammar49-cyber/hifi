"""hifi.core.objects.tags — annotated tag objects.

Reproduces: git's annotated tag object format:

    object <oid>
    type <blob|tree|commit|tag>
    tag <name>
    tagger <sig>            # optional in real git; hifi keeps it optional too
    <blank>
    <message>

Lightweight tags are NOT objects — they are plain refs (Phase 2 territory).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from hifi.core.objects.signatures import Signature
from hifi.core.objects.types import ObjectType


@dataclass
class Tag:
    """An annotated tag pointing at any other object."""

    object_oid: str
    object_type: ObjectType
    name: str
    tagger: Signature | None = None
    message: bytes = b""
    extra_headers: list[tuple[str, str]] = field(default_factory=list)

    @property
    def type(self) -> ObjectType:
        return ObjectType.TAG

    def payload(self) -> bytes:
        lines = [
            f"object {self.object_oid}",
            f"type {self.object_type.to_header()}",
            f"tag {self.name}",
        ]
        if self.tagger is not None:
            lines.append(f"tagger {self.tagger.serialize()}")
        for key, value in self.extra_headers:
            lines.append(f"{key} {value}")
        return ("\n".join(lines) + "\n").encode() + b"\n" + self.message

    @classmethod
    def parse(cls, payload: bytes) -> "Tag":
        try:
            head, message = payload.split(b"\n\n", 1)
        except ValueError:
            raise ValueError("tag object has no blank line separating headers") from None

        object_oid = None
        object_type = None
        name = None
        tagger = None
        extra: list[tuple[str, str]] = []

        for line in head.decode("utf-8", errors="strict").split("\n"):
            key, _, value = line.partition(" ")
            if key == "object":
                object_oid = value
            elif key == "type":
                object_type = ObjectType.from_header(value)
            elif key == "tag":
                name = value
            elif key == "tagger":
                tagger = Signature.parse(value)
            else:
                extra.append((key, value))

        if object_oid is None or object_type is None or name is None:
            raise ValueError("tag missing required object/type/tag header")

        return cls(
            object_oid=object_oid,
            object_type=object_type,
            name=name,
            tagger=tagger,
            message=message,
            extra_headers=extra,
        )