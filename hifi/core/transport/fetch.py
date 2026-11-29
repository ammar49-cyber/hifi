"""hifi.core.transport.fetch - fetch refs from a remote into a repository.

The v0.1 policy is the honest simple one: fetch the full reachable
history of the wanted refs. The pack lands in objects/pack/, the refs
land in refs/remotes/origin/*, and HEAD points at the remote's default
branch.
"""

import hashlib
import zlib
from pathlib import Path

from hifi.core.fs import atomic_write
from hifi.core.hash import compute_id
from hifi.core.pack import varint
from hifi.core.pack.delta import apply_delta
from hifi.core.pack.idx import PackIndex, crc32
from hifi.core.refs.files import LooseRefFile
from hifi.core.refs.names import RefName
from hifi.core.transport.http import TransportError, discover_refs, fetch_pack

PACK_MAGIC = b"PACK"


def fetch_refs(base_url: str, git_dir: Path) -> dict:
    """Clone-style fetch: everything reachable from the advertised branches.

    Returns a dict with 'refs' (name -> oid), 'pack' (pack file name),
    and 'head' (the default branch name).
    """
    refs = discover_refs(base_url)
    if not refs:
        raise TransportError("remote advertised no refs")

    branch_oids = []
    head_branch = None
    for name, oid in refs:
        if name.startswith("refs/heads/"):
            branch_oids.append(oid)
            if head_branch is None:
                head_branch = name[len("refs/heads/"):]

    if not branch_oids:
        raise TransportError("remote has no branches to fetch")

    pack_bytes = fetch_pack(base_url, branch_oids)
    if not pack_bytes.startswith(PACK_MAGIC):
        raise TransportError("server response is not a packfile")

    # store the pack: name it by content so re-fetches dedupe
    name = "pack-" + hashlib.sha1(pack_bytes).hexdigest()[:16]
    packs_dir = Path(git_dir) / "objects" / "pack"
    packs_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(packs_dir / f"{name}.pack", pack_bytes)

    idx_bytes = _build_idx_for(pack_bytes)
    atomic_write(packs_dir / f"{name}.idx", idx_bytes)

    # write remote-tracking refs
    for entry_name, oid in refs:
        if entry_name.startswith("refs/heads/"):
            short = entry_name[len("refs/heads/"):]
            remote_ref = RefName(f"refs/remotes/origin/{short}")
            LooseRefFile(git_dir, remote_ref).write_oid(oid)

    return {
        "refs": {n: o for n, o in refs if n.startswith("refs/heads/")},
        "pack": name,
        "head": head_branch,
    }


def _build_idx_for(pack_bytes: bytes) -> bytes:
    """Index every entry in a pack by streaming it.

    Resolves every entry (including deltas) so the fetched pack is
    immediately queryable through the standard store API.
    """
    if pack_bytes[:4] != PACK_MAGIC:
        raise TransportError("bad pack magic")
    count = int.from_bytes(pack_bytes[8:12], "big")
    data = pack_bytes
    trailer_start = len(data) - 20

    entries = []
    resolved = {}

    pos = 12
    for _ in range(count):
        entry_offset = pos
        obj_type, size, pos = varint.decode_type_and_size(data, pos)

        if obj_type in (1, 2, 3, 4):
            payload, pos = _inflate_at(data, pos, size)
            type_name = varint.type_name(obj_type)
        elif obj_type == 6:
            distance, pos = varint.decode_offset(data, pos)
            base_offset = entry_offset - distance
            base_type, base_payload = resolved[base_offset]
            delta, pos = _inflate_at(data, pos, size)
            payload = apply_delta(base_payload, delta)
            type_name = base_type
        elif obj_type == 7:
            base_oid = data[pos:pos + 20].hex()
            pos += 20
            found = None
            for oid, off, _ in entries:
                if oid == base_oid:
                    found = resolved[off]
                    break
            if found is None:
                raise TransportError(f"REF_DELTA base missing: {base_oid}")
            base_type, base_payload = found
            delta, pos = _inflate_at(data, pos, size)
            payload = apply_delta(base_payload, delta)
            type_name = base_type
        else:
            raise TransportError(f"bad pack entry type {obj_type}")

        oid = compute_id(type_name, payload)
        resolved[entry_offset] = (type_name, payload)
        entries.append((oid, entry_offset, crc32(data[entry_offset:pos])))

    trailer = hashlib.sha1(data[:trailer_start]).digest()
    if data[-20:] != trailer:
        raise TransportError("pack checksum mismatch - fetch corrupted")

    return PackIndex.build(entries, pack_checksum=trailer).serialize()


def _inflate_at(data: bytes, pos: int, expected_size: int):
    """Inflate one zlib stream in-place; returns (payload, next_pos)."""
    d = zlib.decompressobj()
    payload = d.decompress(data[pos:])
    consumed = len(data) - pos - len(d.unused_data)
    if len(payload) != expected_size:
        raise TransportError(
            f"pack entry inflated to {len(payload)}, header promised {expected_size}")
    return payload, pos + consumed