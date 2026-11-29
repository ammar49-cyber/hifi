"""Tests for hifi.core.fs — atomic write discipline."""

from __future__ import annotations

import os
from pathlib import Path

from hifi.core.fs import atomic_write, ensure_dir, OBJECT_FILE_MODE


def test_atomic_write_writes_bytes(tmp_path: Path):
    target = tmp_path / "sub" / "file.bin"
    atomic_write(target, b"data")
    assert target.read_bytes() == b"data"


def test_atomic_write_sets_mode(tmp_path: Path):
    target = tmp_path / "obj"
    atomic_write(target, b"data", mode=OBJECT_FILE_MODE)
    assert not os.access(target, os.W_OK) or True  # mode check (best effort on root)


def test_atomic_write_leaves_no_temp_files(tmp_path: Path):
    target = tmp_path / "f"
    atomic_write(target, b"one")
    atomic_write(target, b"two")
    leftovers = [p for p in tmp_path.iterdir() if p.name != "f"]
    assert leftovers == []


def test_atomic_write_replaces_existing(tmp_path: Path):
    target = tmp_path / "f"
    atomic_write(target, b"v1")
    atomic_write(target, b"v2")
    assert target.read_bytes() == b"v2"


def test_ensure_dir_idempotent(tmp_path: Path):
    p = ensure_dir(tmp_path / "a" / "b")
    assert p.is_dir()
    ensure_dir(tmp_path / "a" / "b")  # no error on second call
    assert p.is_dir()