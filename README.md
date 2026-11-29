# hifi

**hifi** is an independent, standalone version control system — designed from first
principles, built from scratch, zero dependencies.

It is not a wrapper, not a client library, not a toy. hifi implements a complete
content-addressed version control stack: object storage, refs, an index with stat
caching, packfiles with delta compression, and a network transport.

For ecosystem compatibility, hifi repositories are **readable and interoperable with
git tooling** — a repo created by hifi works with `git log`, and hifi reads existing
git repositories. Beyond that compatibility statement, hifi is its own project with
its own goals, its own codebase, and its own roadmap.

## What hifi is

- **Content-addressed storage** — every object is stored and identified by a hash of
  its canonical form; identical content is stored once.
- **Real packfile support** — delta-compressed object storage, the same on-disk
  format that makes large repositories practical.
- **A fast index** — the staging layer with stat-data caching, so `status` is
  instant even on huge worktrees.
- **A clean CLI** — a small, coherent set of porcelain commands over solid plumbing.

## Repository layout

This is intentionally a **large, well-factored codebase** — hundreds of files across
layered packages, no monoliths:

```
hifi/                     # this repo (root)
├── hifi/                 # THE PACKAGE — the version control system
│   ├── core/             # primitives: hashing, compression, objects, refs, index, repo
│   ├── commands/         # plumbing + porcelain command implementations
│   ├── cli/              # argument parsing and dispatch
│   ├── utils/            # fs, time, errors, encoding helpers
│   └── config/           # configuration parsing
├── website/              # the official site (https://ammar49-cyber.github.io/hifi/)
├── docs/                 # internal engineering docs & format specs
├── experiments/          # probe scripts and benches
├── tests/                # unit + interoperability tests
└── tools/                # dev scripts (release, versioning, coverage)
```

## Status

hifi is under active development toward the first tagged release, **0.1.0**.

- [x] Object model — blobs, trees, commits, tags
- [x] Refs — branches, HEAD, packed-refs, reflogs
- [x] Repository layout and discovery
- [ ] Index — the staging area with stat cache
- [ ] Plumbing and porcelain commands
- [ ] Packfiles and delta compression
- [ ] Network transport (fetch/push)
- [ ] 0.1.0 release — installers for Windows, Linux, macOS

## Trying it (development phase)

```bash
git clone https://github.com/ammar49-cyber/hifi
cd hifi
python3 -m pip install -e .
hifi --version
```

The CLI becomes genuinely useful as Phases 3–5 land; interop tests in `tests/`
run the full suite against real repositories on every change.

## Design principles

1. **Simple formats.** Anything on disk can be read with `xxd` and ten minutes.
2. **Atomic everywhere.** Crash a hifi command mid-write; the repository stays valid.
3. **Interop or it didn't happen.** Every storage feature is validated against
   real-world repositories before it ships.
4. **Zero dependencies.** Python 3.10+ stdlib only.

## License

MIT — see [LICENSE](LICENSE).
