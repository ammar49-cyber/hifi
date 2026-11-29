"""Tests for minigit.objects — must pass in Phase 0/1.

Uses real git to produce a loose object, then reads it back with minigit.
This is the interop-or-it-didnt-happen rule in action.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from minigit.objects import oid_of, read_object


def make_scratch_repo(tmp: Path, content: bytes) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp)], check=True)
    f = tmp / "hello.txt"
    f.write_bytes(content)
    subprocess.run(["git", "add", "hello.txt"], cwd=tmp, check=True)
    return tmp / ".git"


def test_read_real_git_blob(tmp_path=None):
    import tempfile as tf
    tmp = Path(tf.mkdtemp())
    content = b"hello hifi\n"
    git_dir = make_scratch_repo(tmp, content)

    oid = oid_of("blob", content)
    obj_type, payload = read_object(git_dir, oid)

    assert obj_type == "blob"
    assert payload == content


def test_oid_matches_git_hash_object():
    content = b"interop or it didn't happen\n"
    out = subprocess.run(
        ["git", "hash-object", "--stdin"],
        input=content, capture_output=True, check=True,
    ).stdout.decode().strip()
    assert out == oid_of("blob", content)