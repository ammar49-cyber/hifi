#!/usr/bin/env python3
"""e02 — peek inside a loose object.

Decodes a loose Git object (zlib-deflated, with a header of the form
"<type> <size>" followed by a NUL byte, then the payload) and verifies
the SHA-1 rule: object_id == sha1(header + NUL + payload).

Usage:
    python3 experiments/e02-peek-loose-object.py <path/to/.git/objects/xx/yyyy...>

If no path is given, it builds a scratch repo in a tempdir and probes its blob,
so it runs standalone:  python3 experiments/e02-peek-loose-object.py
"""

import hashlib
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

NUL = b"\x00"


def decode_loose_object(path: Path) -> None:
    raw = zlib.decompress(path.read_bytes())

    nul = raw.index(NUL)
    header = raw[:nul]
    payload = raw[nul + 1 :]
    obj_type, size_str = header.decode().split()
    size = int(size_str)

    computed_sha = hashlib.sha1(raw).hexdigest()
    expected_sha = path.parent.name + path.name

    print(f"path          : {path}")
    print(f"header        : {header.decode()}")
    print(f"type          : {obj_type}")
    print(f"size          : {size}")
    print(f"payload len   : {len(payload)}  (must equal size)")
    print(f"payload head  : {payload[:120]!r}")
    print(f"sha1(stored)  : {expected_sha}")
    print(f"sha1(computed): {computed_sha}")
    print(f"match         : {computed_sha == expected_sha}")

    assert len(payload) == size, "payload length does not match header size"
    assert computed_sha == expected_sha, "SHA mismatch — object corrupted or not SHA-1 repo"


def find_first_object(git_dir: Path) -> Path:
    for sub in sorted((git_dir / "objects").iterdir()):
        if len(sub.name) == 2 and sub.is_dir():
            for f in sub.iterdir():
                return f
    raise FileNotFoundError("no loose objects found in the repo")


def build_scratch_repo() -> Path:
    tmp = Path(tempfile.mkdtemp())
    repo = tmp / "probe"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "hello.txt").write_text("hello hifi\n")
    subprocess.run(["git", "add", "hello.txt"], cwd=repo, check=True)
    return repo / ".git"


def main() -> None:
    if len(sys.argv) == 2:
        obj_path = Path(sys.argv[1])
    else:
        obj_path = find_first_object(build_scratch_repo())
    decode_loose_object(obj_path)
    print("e02 OK — loose object format verified")


if __name__ == "__main__":
    main()
