"""hifi tag — list, create lightweight or annotated tags.

Porcelain. Without args: list tags. With a name: create a tag object
pointing at the target commit (annotated) and write refs/tags/<name>.
"""

from __future__ import annotations

import time

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.names import RefName
from hifi.core.refs.reflog import RefLog
from hifi.core.objects.signatures import Signature
from hifi.core.objects.tags import Tag
from hifi.core.objects.types import ObjectType


@register("tag", "list or create tags", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    name = getattr(args, "name", None)
    annotate = getattr(args, "annotate", False) or getattr(args, "message", None)
    message = getattr(args, "message", None) or ""

    if not name:
        for tag_ref in ctx.resolver.all_refs("refs/tags/"):
            print(tag_ref.name)
        return 0

    target = getattr(args, "target", None) or "HEAD"
    resolved = ctx.resolver.resolve(target)
    oid = resolved.peeled_oid or resolved.oid

    sig = Signature(name="hifi", email="hifi@localhost",
                    timestamp=int(time.time()), tz_offset="+0000")

    if annotate:
        tag = Tag(
            object_oid=oid,
            object_type=ObjectType.COMMIT,
            name=name,
            tagger=sig,
            message=message.encode() + b"\n" if message else b"",
        )
        point_at = ctx.store.write(ObjectType.TAG, tag.payload())
    else:
        point_at = oid  # lightweight: the ref points straight at the commit

    ref = RefName.tag(name)
    LooseRefFile(ctx.repo.git_dir, ref).write_oid(point_at)
    return 0