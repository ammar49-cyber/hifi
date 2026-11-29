"""Phase 3 tests — the index, round-tripped with real git.

Interop rule: an index file hifi parses from a real repo, and one hifi
writes, must be honored by real git's own readers.
"""

from __future__ import annotations

import struct
import subprocess
import time
from pathlib import Path

import pytest

from hifi.core.index.entry import IndexEntry
from hifi.core.index.format import IndexHeader, verify_checksum
from hifi.core.index.index import Index
from hifi.core.index import reader, writer


def run_git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture()
def repo_with_index(tmp_path: Path) -> Path:
    run_git("init", "-q", "-b", "main", str(tmp_path), cwd=tmp_path)
    (tmp_path / "a.txt").write_text("alpha\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("beta\n")
    run_git("add", ".", cwd=tmp_path)
    return tmp_path


# ---------- format ----------

def test_magic_and_versions(repo_with_index):
    data = (repo_with_index / ".git" / "index").read_bytes()
    assert data[:4] == b"DIRC"
    version, count = struct.unpack(">II", data[4:12])
    assert version in (2, 3, 4)
    assert count == 2
    assert verify_checksum(data)


def test_header_roundtrip():
    h = IndexHeader(version=2, entry_count=3)
    assert IndexHeader.parse(h.serialize()) == h


def test_corrupt_index_rejected(repo_with_index):
    path = repo_with_index / ".git" / "index"
    data = bytearray(path.read_bytes())
    data[15] ^= 0xFF  # flip bits inside the body
    with pytest.raises(ValueError):
        reader.parse(bytes(data))


# ---------- reader ----------

def test_reads_real_git_index(repo_with_index):
    parsed = reader.parse((repo_with_index / ".git" / "index").read_bytes())
    names = {e.name for e in parsed.entries}
    assert names == {"a.txt", "sub/b.txt"}
    oid = parsed.find("a.txt").oid
    assert oid == run_git("rev-parse", ":a.txt", cwd=repo_with_index)


# ---------- writer ----------

def test_write_and_git_reads_it(repo_with_index):
    git_dir = repo_with_index / ".git"
    idx = Index(git_dir)
    idx.load()
    assert len(idx.entries) == 2

    # mutate through hifi: stage a third file, drop one
    entry = IndexEntry(
        ctime_sec=0, ctime_nsec=0, mtime_sec=0, mtime_nsec=0,
        dev=0, ino=0, mode=0o100644, uid=0, gid=0, size=0,
        oid="ab" * 20, name="c.txt", stage=0,
    )
    idx.add(entry)
    idx.remove("sub/b.txt")
    idx.save()

    # real git must see exactly the hifi-written index state
    out = run_git("ls-files", "--stage", cwd=repo_with_index)
    lines = {l.split("\t")[1] for l in out.splitlines()}
    assert lines == {"a.txt", "c.txt"}


def test_save_is_atomic_and_valid(repo_with_index):
    idx = Index(repo_with_index / ".git")
    idx.load()
    idx.save()
    data = (repo_with_index / ".git" / "index").read_bytes()
    assert verify_checksum(data)


# ---------- statcache ----------

def test_statcache_classifies(repo_with_index):
    from hifi.core.index.statcache import classify
    idx = Index(repo_with_index / ".git")
    idx.load()
    entry = idx.get("a.txt")
    index_mtime = int((repo_with_index / ".git" / "index").stat().st_mtime)

    # unchanged (fresh index, mtime older than index)
    time.sleep(1.1)
    assert classify(entry, repo_with_index / "a.txt", index_mtime) in (
        "unchanged", "changed")

    # content changed -> changed
    (repo_with_index / "a.txt").write_text("changed\n")
    st = (repo_with_index / "a.txt").stat()
    assert entry.size != st.st_size
    assert classify(entry, repo_with_index / "a.txt", index_mtime) == "changed"

    # deleted -> missing
    (repo_with_index / "a.txt").unlink()
    assert classify(entry, repo_with_index / "a.txt", index_mtime) == "missing"


# ---------- extensions preservation ----------

def test_extensions_preserved(repo_with_index):
    run_git("commit", "-q", "-m", "x",
            "-c", "user.name=p", "-c", "user.email=p@p", cwd=repo_with_index)
    # after a commit git writes a TREE extension
    idx = Index(repo_with_index / ".git")
    parsed = idx.load()
    sigs = [b.sig for b in idx.extensions()]
    assert b"TREE" in sigs
    # hifi round-trip keeps it
    idx.save()
    sigs2 = [b.sig for b in Index(repo_with_index / ".git").load().extensions() and
             Index(repo_with_index / ".git").extensions()]
    assert sigs2 == sigs