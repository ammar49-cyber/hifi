"""Tests for hifi.core.repo — discovery and init parity with git."""

from __future__ import annotations

import subprocess
from pathlib import Path

from hifi.core.repo import NoRepoError, Repository


def test_discover_finds_git_repo(scratch_repo):
    found = Repository.discover(scratch_repo.worktree)
    assert found.git_dir == scratch_repo.git_dir


def test_discover_walks_up(tmp_path: Path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    found = Repository.discover(tmp_path / "a" / "b")
    assert found.git_dir == git_dir


def test_discover_rejects_outside_repo(tmp_path: Path):
    try:
        Repository.discover(tmp_path)
        assert False, "should have raised"
    except NoRepoError:
        pass


def test_init_creates_git_skeleton(hifi_repo):
    assert (hifi_repo.git_dir / "HEAD").read_text() == "ref: refs/heads/main\n"
    assert (hifi_repo.git_dir / "objects").is_dir()
    assert (hifi_repo.git_dir / "refs" / "heads").is_dir()
    assert (hifi_repo.git_dir / "refs" / "tags").is_dir()
    assert "repositoryformatversion" in (hifi_repo.git_dir / "config").read_text()


def test_init_rejects_existing(tmp_path: Path):
    Repository.init(tmp_path)
    try:
        Repository.init(tmp_path)
        assert False, "should have raised"
    except FileExistsError:
        pass


def test_hifi_init_is_usable_by_real_git(tmp_path: Path):
    """Interop: a repo hifi created must be valid for real git."""
    repo = Repository.init(tmp_path, branch="main")
    (tmp_path / "file.txt").write_text("x\n")
    subprocess.run(["git", "add", "file.txt"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.name=p", "-c", "user.email=p@p",
         "commit", "-q", "-m", "first"],
        cwd=tmp_path, check=True,
    )
    assert (repo.git_dir / "refs" / "heads" / "main").exists()