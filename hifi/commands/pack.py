"""hifi pack - pack loose objects into a delta-compressed packfile.

Maintenance command: reads every loose object, builds one pack with
delta selection against recent same-type objects, writes pack + idx
atomically, then removes the loose copies.
"""

from hifi.commands.context import Context
from hifi.commands.registry import register
from hifi.core.pack.store import PackStore


@register("pack", "pack loose objects into a packfile", porcelain=True)
def run(args) -> int:
    ctx: Context = args.context
    store = PackStore(ctx.repo.objects_dir)
    loose = list(store.iter_loose_oids())
    if not loose:
        print("nothing to pack - no loose objects")
        return 0

    name = store.repack_all()
    print(f"packed {len(loose)} objects into {name}.pack")
    return 0