# hifi — an alternative of git

**hifi** is a clean-room reverse-engineering project turned real product:
first we dissect how **Git actually works under the hood** (objects, refs, index,
packfiles, transport), then we rebuild the core from scratch as **hifi** —
a standalone, from-scratch alternative to git.

> Goal: by the end of this project, no version-control behavior should feel like magic.
> We want to know *exactly* what happens when you `add`, `commit`, `push`, and `fetch` —
> and prove it by running an implementation of our own that interoperates with real Git.

## Why reverse engineer Git?

- Git is one of the most widely used but least understood tools in software.
- Its internals (content-addressed object store, delta compression, ref negotiation) are a masterclass in systems design.
- Understanding them makes you better at debugging repos, recovering "lost" commits, writing tooling, and interviewing 🙂
- Reimplementing a subset proves real understanding — reading alone doesn't.

## Methodology

1. **Observe** — run real Git commands against scratch repos and inspect `.git/` before/after.
2. **Dissect** — decode on-disk formats (loose objects, index, packfiles) with hand-written parsers.
3. **Verify** — cross-check findings against public Git documentation and the official source.
4. **Rebuild** — implement each piece in the `hifi` package and test interop with real Git repos.

## Scope of the codebase

This is intentionally a **large, well-factored codebase** — hundreds of files across
many modules, mirroring the real architecture instead of one monolith:

```
hifi/                     # this repo (root)
├── hifi/                 # THE PACKAGE — the alternative of git
│   ├── core/             # primitives: hashing, compression, objects, repo
│   ├── commands/         # plumbing + porcelain command implementations
│   ├── cli/              # argument parsing and dispatch
│   ├── utils/            # fs, time, errors, encoding helpers
│   └── config/           # config file parsing, repo discovery rules
├── docs/                 # phase-by-phase findings & format specs
├── experiments/          # probe scripts that exercise real git internals
├── tests/                # unit + interop tests (vs real git)
├── tools/                # dev scripts (release, format, coverage)
└── minigit/              # legacy shim kept until full removal (deprecated)
```

## Phase plan

| Phase | Focus | Key deliverable |
|-------|-------|-----------------|
| 0 | Setup & tooling: scratch repos, hex-dump workflow | `docs/phase-0-setup.md` ✅ |
| 1 | Object model: blobs, trees, commits, tags; loose objects, zlib, SHA-1/SHA-256 | `docs/phase-1-objects.md` + `hifi/core/objects/` |
| 2 | Refs: branches, tags, HEAD, symbolic refs, reflogs | `docs/phase-2-refs.md` + `hifi/core/refs/` |
| 3 | The index (staging area): `.git/index` format, extensions, stat caching | `docs/phase-3-index.md` + `hifi/core/index/` |
| 4 | Plumbing: `hash-object`, `cat-file`, `write-tree`, `commit-tree`, `update-ref` | `hifi/commands/` |
| 5 | Packfiles & deltification: `.pack`/`.idx` formats, delta chains | `docs/phase-5-packfiles.md` + `hifi/core/pack/` |
| 6 | Transport & protocol: SSH/HTTP smart protocols, v0 vs v2, negotiation | `docs/phase-6-protocol.md` + `hifi/transport/` |
| 7 | Full hifi client: init, add, commit, log, branch, clone (read side) | tagged v0.1 release, interop tests vs real Git |

## Rules of engagement

- **Clean-room where it matters:** behavior is derived from observation and public docs; the official Git
  source is used to *verify* findings, not copy code.
- **Everything is an experiment until it round-trips with real Git.**
- Notes are written for our future selves: assume zero prior Git-internals knowledge.

## Progress

- [x] Phase 0 — plan + tooling
- [ ] Phase 1 — object model
- [ ] Phase 2 — refs
- [ ] Phase 3 — index
- [ ] Phase 4 — plumbing commands
- [ ] Phase 5 — packfiles
- [ ] Phase 6 — transport/protocol
- [ ] Phase 7 — hifi v0.1

## References

- Pro Git book, Ch. 10 "Git Internals" — <https://git-scm.com/book/en/v2/Git-Internals-Plumbing-and-Porcelain>
- Git packfile format — <https://git-scm.com/docs/pack-format>
- Transfer protocol v2 — <https://git-scm.com/docs/protocol-v2>
