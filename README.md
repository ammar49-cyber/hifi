# hifi — Reverse Engineering Git

A clean-room reverse-engineering project to understand **how Git actually works under the hood** —
by dissecting its internals (objects, refs, index, packfiles, transport) and then rebuilding the core
from scratch in a minimal client we call **minigit**.

> Goal: by the end of this project, no `git` command should feel like magic.
> We want to know *exactly* what happens when you `git add`, `git commit`, `git push`, and `git fetch`.

---

## Why reverse engineer Git?

- Git is one of the most widely used but least understood tools in software.
- Its internals (content-addressed object store, delta compression, ref negotiation) are a masterclass in systems design.
- Understanding them makes you better at debugging repos, recovering "lost" commits, writing tooling, and interviewing 🙂
- Reimplementing a subset proves real understanding — reading alone doesn't.

## Methodology

1. **Observe** — run real Git commands against scratch repos and inspect `.git/` before/after.
2. **Dissect** — decode on-disk formats (loose objects, index, packfiles) with hand-written parsers.
3. **Verify** — cross-check findings against public Git documentation and the official source.
4. **Rebuild** — implement each piece in `minigit/` and test interop with real Git repos.

## Phase plan

| Phase | Focus | Key deliverable |
|-------|-------|-----------------|
| 0 | Setup & tooling: build Git from source, scratch repos, hex-dump workflow | `docs/phase-0-setup.md` |
| 1 | Object model: blobs, trees, commits, tags; loose objects, zlib, SHA-1/SHA-256 IDs | `docs/phase-1-objects.md` + object read/write in minigit |
| 2 | Refs: branches, tags, HEAD, symbolic refs, reflogs | `docs/phase-2-refs.md` + ref read/update in minigit |
| 3 | The index (staging area): `.git/index` format, extensions, stat caching | `docs/phase-3-index.md` + index parser |
| 4 | Plumbing: `hash-object`, `cat-file`, `write-tree`, `commit-tree`, `update-ref` | minigit equivalents |
| 5 | Packfiles & deltification: `.pack`/`.idx` formats, delta chains, pack reuse | `docs/phase-5-packfiles.md` + pack reader |
| 6 | Transport & protocol: SSH/HTTP smart protocols, v0 vs v2, fetch/push negotiation | `docs/phase-6-protocol.md` + fetch/push prototype |
| 7 | Full minigit client: init, add, commit, log, branch, clone (read side) | tagged v0.1 release, interop tests vs real Git |

## Repository layout (planned)

```
hifi/
├── README.md            # this file — project overview & plan
├── AGENTS.md            # operating manual for AI coding agents
├── docs/                # phase-by-phase findings & format specs
├── experiments/         # one-off scripts that probe Git internals
├── minigit/             # the clean-room reimplementation
└── tests/               # interop + unit tests
```

## Rules of engagement

- **Clean-room where it matters:** behavior is derived from observation and public docs; the official Git
  source is used to *verify* findings, not copy code.
- **Everything is an experiment until it round-trips with real Git.**
- Notes are written for our future selves: assume zero prior Git-internals knowledge.

## Progress

- [x] Phase 0 — plan drafted (this README)
- [ ] Phase 1 — object model
- [ ] Phase 2 — refs
- [ ] Phase 3 — index
- [ ] Phase 4 — plumbing commands
- [ ] Phase 5 — packfiles
- [ ] Phase 6 — transport/protocol
- [ ] Phase 7 — minigit v0.1

## References

- Pro Git book, Ch. 10 "Git Internals" — <https://git-scm.com/book/en/v2/Git-Internals-Plumbing-and-Porcelain>
- Git packfile format — <https://git-scm.com/docs/pack-format>
- Transfer protocol v2 — <https://git-scm.com/docs/protocol-v2>
