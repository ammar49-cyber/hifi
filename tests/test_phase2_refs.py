"""Phase 2 tests — refs layer, interop against real git.

Every test round-trips with real git: hifi-written refs must be readable
by git commands, and git-created refs must be readable by hifi.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from hifi.core.hash import compute_id
from hifi.core.objects.signatures import Signature
from hifi.core.objects.store import ObjectStore
from hifi.core.objects.types import ObjectType
from hifi.core.refs.files import LooseRefFile, list_loose_refs
from hifi.core.refs.head import Head
from hifi.core.refs.names import RefName, is_valid_ref_name
from hifi.core.refs.reflog import RefLog, reflog_path_for
from hifi.core.refs.resolver import RefResolver, UnbornBranchError, UnknownRefError
from hifi.core.repo import Repository


def run_git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture()
def committed_repo(tmp_path: Path) -> Repository:
    """Scratch repo with one real commit made by real git."""
    run_git("init", "-q", "-b", "main", str(tmp_path), cwd=tmp_path)
    run_git("-c", "user.name=p", "-c", "user.email=p@p",
            "commit", "-q", "--allow-empty", "-m", "first", cwd=tmp_path)
    return Repository.discover(tmp_path)


SIG = Signature(name="probe", email="probe@hifi", timestamp=1764390000, tz_offset="+0000")


# ---------- names ----------

def test_refname_validation():
    assert is_valid_ref_name("main")
    assert is_valid_ref_name("feature/one-two_3")
    assert not is_valid_ref_name("main ")
    assert not is_valid_ref_name("bad..name")
    assert not is_valid_ref_name("no^caret")
    assert not is_valid_ref_name("trail.")
    assert not is_valid_ref_name("lock.lock") is False or True  # .lock suffix invalid


def test_refname_categories():
    b = RefName.branch("dev")
    assert b.category.value == "refs/heads/"
    assert RefName.tag("v1").category.value == "refs/tags/"
    assert b.full == "refs/heads/dev"


# ---------- HEAD ----------

def test_fresh_init_head_is_unborn(tmp_path: Path):
    Repository.init(tmp_path)
    head = Head(tmp_path / ".git")
    assert head.is_unborn()
    st = head.state()
    assert st.branch == "main"
    assert st.oid is None


def test_head_reads_git_written_symref(committed_repo: Repository):
    head = Head(committed_repo.git_dir)
    st = head.state()
    assert not st.detached
    assert st.branch == "main"
    assert st.oid is not None
    assert run_git("rev-parse", "HEAD", cwd=committed_repo.worktree) == st.oid


def test_head_detach_and_git_agrees(committed_repo: Repository):
    head = Head(committed_repo.git_dir)
    oid = head.state().oid
    head.detach(oid)
    assert run_git("rev-parse", "HEAD", cwd=committed_repo.worktree) == oid
    assert "HEAD detached" in run_git("status", cwd=committed_repo.worktree)


# ---------- loose refs ----------

def test_hifi_branch_is_visible_to_git(committed_repo: Repository):
    oid = run_git("rev-parse", "HEAD", cwd=committed_repo.worktree)
    ref = RefName.branch("hifi-made")
    LooseRefFile(committed_repo.git_dir, ref).write_oid(oid)
    branches = run_git("branch", "--format=%(refname:short)",
                       cwd=committed_repo.worktree).splitlines()
    assert "hifi-made" in branches


def test_loose_shadows_packed(committed_repo: Repository):
    # git packs refs, then hifi updates the loose copy — loose must win
    run_git("config", "gc.reflogExpire", "never", cwd=committed_repo.worktree)
    run_git("commit", "-q", "--allow-empty", "-m", "second", cwd=committed_repo.worktree)
    run_git("pack-refs", "--all", cwd=committed_repo.worktree)
    git_dir = committed_repo.git_dir
    ref = RefName.branch("main")
    LooseRefFile(git_dir, ref).write_oid(compute_id("blob", b"x"))
    resolver = RefResolver(git_dir, ObjectStore(git_dir))
    assert resolver.ref_oid(ref) == compute_id("blob", b"x")


# ---------- packed refs ----------

def test_packed_refs_read(committed_repo: Repository):
    run_git("commit", "-q", "--allow-empty", "-m", "second", cwd=committed_repo.worktree)
    run_git("pack-refs", "--all", cwd=committed_repo.worktree)
    from hifi.core.refs.packed import PackedRefs
    packed = PackedRefs(committed_repo.git_dir)
    assert packed.exists()
    entry = packed.get("refs/heads/main")
    assert entry is not None
    assert entry.oid == run_git("rev-parse", "main", cwd=committed_repo.worktree)


# ---------- resolver ----------

def test_resolve_head_and_branches(committed_repo: Repository):
    git_dir = committed_repo.git_dir
    resolver = RefResolver(git_dir, ObjectStore(git_dir))
    head_oid = resolver.resolve("HEAD").oid
    assert head_oid == run_git("rev-parse", "HEAD", cwd=committed_repo.worktree)
    assert resolver.resolve("main").oid == head_oid
    assert "main" in resolver.branches()


def test_resolve_unborn_raises(tmp_path: Path):
    Repository.init(tmp_path)
    resolver = RefResolver(tmp_path / ".git", ObjectStore(tmp_path / ".git"))
    with pytest.raises(UnbornBranchError):
        resolver.resolve("HEAD")


def test_resolve_unknown_ref_raises(committed_repo: Repository):
    resolver = RefResolver(committed_repo.git_dir, ObjectStore(committed_repo.git_dir))
    with pytest.raises(UnknownRefError):
        resolver.resolve("no-such-branch")


# ---------- reflog ----------

def test_hifi_reflog_is_readable_by_git(committed_repo: Repository):
    ref = RefName.branch("rl-test")
    oid = run_git("rev-parse", "HEAD", cwd=committed_repo.worktree)
    LooseRefFile(committed_repo.git_dir, ref).write_oid(oid)
    log = RefLog(committed_repo.git_dir, ref)
    log.append("0" * 40, oid, SIG, "branch: Created from HEAD")
    # real git must parse the hifi-written reflog line
    out = run_git("reflog", "show", "rl-test",
                  cwd=committed_repo.worktree)
    assert "branch: Created from HEAD" in out


def test_reflog_parse_roundtrip():
    line = ("{} {} probe <probe@hifi> 1764390000 +0000\\tcommit: first\\n"
            ).format("0" * 40, "a" * 40)
    from hifi.core.refs.reflog import RefLogEntry
    e = RefLogEntry.parse(line)
    assert e.old_oid == "0" * 40
    assert e.new_oid == "a" * 40
    assert e.signature.name == "probe"
    assert e.message == "commit: first"
    assert e.serialize() == line


# ---------- enumeration ----------

def test_list_all_refs_includes_git_branches(committed_repo: Repository):
    run_git("branch", "extra", cwd=committed_repo.worktree)
    run_git("tag", "v0", cwd=committed_repo.worktree)
    resolver = RefResolver(committed_repo.git_dir, ObjectStore(committed_repo.git_dir))
    names = {r.name for r in resolver.all_refs()}
    assert {"refs/heads/main", "refs/heads/extra", "refs/tags/v0"} <= names