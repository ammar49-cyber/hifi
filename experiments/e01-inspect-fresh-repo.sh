#!/usr/bin/env bash
# e01 — inspect a fresh repo through its first commit.
#
# Runs real git commands against a throwaway repo and snapshots .git/ after
# every step. The diffs between snapshots are the raw material for our
# reverse-engineering notes. Run:  bash experiments/e01-inspect-fresh-repo.sh
set -euo pipefail

SCRATCH=$(mktemp -d)
trap 'rm -rf "$SCRATCH"' EXIT
cd "$SCRATCH"

echo "== step 0: git init =="
git init probe
cd probe

snapshot() {
  find .git -type f | sort
}

echo
echo "== .git/ after init =="
snapshot
echo "-- HEAD content --"
cat .git/HEAD
echo "-- config content --"
cat .git/config

echo
echo "== step 1: create a file =="
echo "hello hifi" > hello.txt
echo "== step 2: git add hello.txt =="
git add hello.txt
echo "-- new .git files after add (vs a snapshot taken mentally right after init) --"
snapshot
echo "-- objects on disk --"
find .git/objects -type f
echo "-- git cat-file -t  --"
git cat-file -t $(git hash-object hello.txt)
echo "-- git cat-file -p  --"
git cat-file -p $(git hash-object hello.txt)

echo
echo "== step 3: git commit =="
git -c user.name=probe -c user.email=probe@probe commit -m "first"
echo "-- refs after commit --"
find .git/refs -type f
echo "-- branch head --"
cat .git/refs/heads/master 2>/dev/null || cat .git/refs/heads/main
echo "-- HEAD now --"
cat .git/HEAD
echo "-- cat-file -t of branch tip --"
git cat-file -t $(git rev-parse HEAD)
echo "-- cat-file -p of commit --"
git cat-file -p HEAD
echo "-- tree of HEAD --"
git ls-tree HEAD

echo
echo "== done. Everything above is evidence; record it in experiments/README.md =="
