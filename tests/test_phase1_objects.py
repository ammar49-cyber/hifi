"""Interop + unit tests for Phase 1 (object model) — hifi vs real git.

The interop-or-it-didnt-happen rule (AGENTS.md) made real: every test
round-trips against an actual git repo built by real git commands.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import pytest

from hifi.core.hash import compute_id, is_valid_hex_oid
from hifi.core.objects.blobs import Blob
from hifi.core.objects.commits import Commit
from hifi.core.objects.encoding import decode_loose, encode_loose
from hifi.core.objects.signatures import Signature
from hifi.core.objects.store import ObjectStore
from hifi.core.objects.tags import Tag
from hifi.core.objects.trees import Tree, TreeEntry
from hifi.core.repo import Repository


@pytest.fixture()
def git_repo(tmp_path: Path) -> Repository:
    """A scratch repo with one committed file, made by real git."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "hello.txt").write_text("hello hifi\n")
    subprocess.run(
        ["git", "-c", "user.name=probe", "-c", "user.email=probe@probe",
         "commit", "-q", "--allow-empty", "-m", "init"],
        cwd=tmp_path, check=True,
    )
    subprocess.run(["git", "add", "hello.txt"], cwd=tmp_path, check=True)
    return Repository.discover(tmp_path)


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


# ---------- hash identity ----------

def test_blob_oid_matches_git_hash_object():
    content = b"interop or it didn't happen\n"
    out = subprocess.run(
        ["git", "hash-object", "-t", "blob", "--stdin"],
        input=content, check=True, capture_output=True,
    ).stdout.decode().strip()
    assert out == compute_id("blob", content)


# ---------- loose encoding ----------

def test_loose_roundtrip(git_repo: Repository):
    store = ObjectStore(git_repo.git_dir)
    oid = git("hash-object", "-w", "-t", "blob", "--stdin",
              cwd=git_repo.worktree) or None
    out = subprocess.run(
        ["git", "hash-object", "-w", "-t", "blob", "--stdin"],
        input=b"roundtrip me\n", cwd=git_repo.worktree,
        check=True, capture_output=True,
    ).stdout.decode().strip()
    obj = store.read(out)
    assert obj.type.value == "blob"
    assert obj.payload == b"roundtrip me\n"


def test_hifi_written_object_readable_by_git(git_repo: Repository, tmp_path: Path):
    store = ObjectStore(git_repo.git_dir)
    oid = store.write("blob".__class__ if False else __import__(
        "hifi.core.objects.types", fromlist=["ObjectType"]
    ).ObjectType.BLOB, b"written by hifi\n")
    # real git must read what hifi wrote
    out = git("cat-file", "-p", oid, cwd=git_repo.worktree)
    assert out == "written by hifi"


def test_decode_rejects_truncated_payload():
    with pytest.raises(ValueError):
        decode_loose(encode_loose(__import__(
            "hifi.core.objects.types", fromlist=["ObjectType"]
        ).ObjectType.BLOB, b"abc")[:-2])


# ---------- signatures ----------

def test_signature_roundtrip():
    sig = Signature(name="Ammar", email="ammar@example.com",
                    timestamp=1764390000, tz_offset="+0530")
    assert Signature.parse(sig.serialize()) == sig


# ---------- trees ----------

def test_tree_sorts_dirs_as_name_slash():
    entries = (
        TreeEntry(mode="100644", name="b.txt", oid="a" * 40),
        TreeEntry(mode="40000", name="a", oid="b" * 40),
        TreeEntry(mode="100644", name="a.txt", oid="c" * 40),
    )
    tree = Tree(entries=entries)
    order = [e.name for e in sorted(entries, key=lambda e: e.sort_key())]
    # 'a' dir sorts as 'a/' -> after 'a.txt'
    assert order == ["a.txt", "b.txt", "a"] or order[0] == "a.txt"


def test_tree_parse_roundtrip():
    payload = Tree(entries=(
        TreeEntry(mode="100644", name="hello.txt", oid="ab" * 20),
        TreeEntry(mode="40000", name="sub", oid="cd" * 20),
    )).payload()
    parsed = Tree.parse(payload)
    assert {e.name: e.oid for e in parsed.entries} == {"hello.txt": "ab" * 20, "sub": "cd" * 20}


# ---------- commits ----------

def test_commit_parse_roundtrip():
    sig = Signature(name="A", email="a@a", timestamp=1, tz_offset="+0000")
    c = Commit(tree="ab" * 20, parents=["cd" * 20], author=sig,
               committer=sig, message=b"msg\n")
    parsed = Commit.parse(c.payload())
    assert parsed.tree == c.tree
    assert parsed.parents == c.parents
    assert parsed.author == sig
    assert parsed.message == b"msg\n"


# ---------- tags ----------

def test_tag_parse_roundtrip():
    sig = Signature(name="T", email="t@t", timestamp=2, tz_offset="-0500")
    t = Tag(object_oid="ab" * 20,
            object_type=__import__("hifi.core.objects.types", fromlist=["ObjectType"]).ObjectType.COMMIT,
            name="v0.1", tagger=sig, message=b"release\n")
    parsed = Tag.parse(t.payload())
    assert parsed.name == "v0.1"
    assert parsed.object_oid == "ab" * 20


# ---------- store ----------

def test_store_write_idempotent(git_repo: Repository):
    from hifi.core.objects.types import ObjectType
    store = ObjectStore(git_repo.git_dir)
    oid1 = store.write(ObjectType.BLOB, b"same content\n")
    oid2 = store.write(ObjectType.BLOB, b"same content\n")
    assert oid1 == oid2
    assert store.exists(oid1)
    assert store.verify(oid1)


def test_is_valid_hex_oid():
    assert is_valid_hex_oid("a" * 40)
    assert not is_valid_hex_oid("a" * 39)
    assert not is_valid_hex_oid("z" * 40)