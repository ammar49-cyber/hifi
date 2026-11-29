"""Shared test fixtures: scratch repos made by real git, and helpers."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from hifi.core.repo import Repository


def run_git(*args: str, cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=check,
        capture_output=True, text=True,
    )


@pytest.fixture()
def scratch_repo(tmp_path: Path) -> Repository:
    """Fresh git repo, one committed file — built entirely by real git."""
    run_git("init", "-q", "-b", "main", str(tmp_path), cwd=tmp_path)
    (tmp_path / "hello.txt").write_text("hello hifi\n")
    run_git("add", "hello.txt", cwd=tmp_path)
    run_git(
        "-c", "user.name=probe", "-c", "user.email=probe@probe",
        "commit", "-q", "-m", "first",
        cwd=tmp_path,
    )
    return Repository.discover(tmp_path)


@pytest.fixture()
def hifi_repo(tmp_path: Path) -> Repository:
    """Fresh repo created by hifi's own init (init parity is the point)."""
    return Repository.init(tmp_path, branch="main")