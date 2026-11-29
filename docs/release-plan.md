# hifi-0.1.0 Release Plan

Everything below ships at the **0.1.0 release** — not before. Until then,
hifi is installable from source only. This document exists so the release
is designed now and executed mechanically later. No improvising on release day.

## Definition of "ready for 0.1.0"

- [ ] Phases 1–4 complete (objects, refs, index, plumbing commands)
- [ ] Phase 5 complete enough to *read* packfiles (clone support)
- [ ] Full test suite green, including every interop test vs real git
- [ ] `hifi` CLI usable end-to-end: `init`, `add`, `commit`, `log`, `branch`, `tag`, `status`, `cat-file`, `hash-object`

## Release artifacts (all uploaded to the GitHub Release)

| Platform | Artifact | Built by |
|----------|----------|----------|
| Windows x64 | `hifi-0.1.0-x86_64-windows.exe` | PyInstaller onefile, signed if a cert exists |
| Windows x64 | `hifi-0.1.0-x86_64-windows-setup.exe` | Inno Setup (optional, after onefile proves itself) |
| Linux x64 | `hifi-0.1.0-x86_64-linux` | static single binary (PyInstaller) |
| Linux x64 | `hifi_0.1.0_amd64.deb` | dpkg package, `/usr/local/bin` |
| Linux x64 | `hifi-0.1.0-1.x86_64.rpm` | rpmbuild |
| macOS universal | `hifi-0.1.0-universal-apple` | PyInstaller onefile |
| Any (pip) | `hifi-0.1.0.tar.gz` + wheel | `python -m build` |

## Build pipeline (GitHub Actions, `tools/release-workflow.yml`)

1. Tag `v0.1.0` → workflow triggers
2. Matrix: `ubuntu-latest`, `windows-latest`, `macos-latest`
3. Each job: checkout → `python -m build` → run tests → PyInstaller → upload artifact
4. Linux job additionally builds .deb and .rpm in a container
5. Release job: gather artifacts, generate release notes from `docs/release-notes/`, publish GitHub Release with all files attached
6. Website's download links point at the release; `website/assets/` holds checksums (`SHA256SUMS.txt`)

## Versioning rules

- Semantic versioning from 0.1.0 onward
- Version lives in exactly one place: `hifi/__init__.py` (`__version__`)
- Everything else (pyproject, installer manifests, website) derives from it; a `tools/bump-version.py` script keeps them in sync

## Website at release time

- Flip roadmap items to "done" on the landing page
- Add a Download section with platform buttons → GitHub Release links
- Publish `SHA256SUMS.txt` + signing notes in `website/docs/install.html`

## Signing

- SBOM (CycloneDX) attached to the release
- Checksums for every artifact; GPG sign `SHA256SUMS.txt` when a key exists
- Windows: sign the .exe with a code-signing cert if available; otherwise document the checksum check

## Release-day checklist

- [ ] All tests green on all three OSes (CI)
- [ ] Version bumped via `tools/bump-version.py 0.1.0`
- [ ] Tag `v0.1.0` pushed
- [ ] CI release workflow publishes all artifacts
- [ ] Website download links live
- [ ] Announcement notes in `docs/release-notes/0.1.0.md`
