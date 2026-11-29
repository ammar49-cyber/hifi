# Phase 8 - Release 0.1.0

Release engineering: the workflow file (committed via web UI, see
note), pip publishing, and the release notes.

## Release workflow

`.github/workflows/release.yml` must be created via the web UI (the
API-connected token cannot write the workflows directory - same
guardrail as the Pages workflow). Paste the workflow below, verbatim:

```yaml
name: Release

on:
  push:
    tags: ["v*"]
  workflow_dispatch: {}

jobs:
  build-and-publish:
    runs-on: ubuntu-latest
    permissions:
      contents: write
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Test
        run: |
          python -m pip install pytest
          python -m pytest tests/
      - name: Build distributions
        run: |
          python -m pip install build
          python -m build
      - name: Publish to PyPI
        uses: pypa/gh-action-pypi-publish@release/v1
      - name: Attach artifacts to GitHub Release
        uses: softprops/action-gh-release@v2
        with:
          files: dist/*
```

## PyPI publishing

- Trusted publishing (OIDC) - no API token to manage; configure once in
  PyPI: add publisher GitHub repository ammar49-cyber/hifi,
  workflow Release, environment default.
- Result: `pip install hifi` works globally on any machine with
  Python 3.10+, and `hifi update` can self-upgrade via pip.

## hifi update contract

- Checks the GitHub releases API for the newest tag.
- Newer version exists: upgrades via pip, prints the new version.
- No newer version: prints exactly `Ur HIFI is already upto-date`.
- Pre-release local versions (0.1.0-dev) sort below their release.

## Release-day sequence

1. All tests green on main
2. `python tools/bump_version.py 0.1.0`
3. Commit the version bump, open PR, merge
4. Tag v0.1.0 and push the tag
5. The Release workflow tests, builds, publishes to PyPI, attaches
   dist files to the GitHub release
6. Verify: `pip install hifi && hifi --version && hifi update`

## Installer matrix (post-0.1.0, per docs/release-plan.md)

The .exe/.deb/.rpm/static-binary matrix remains planned for after the
pip release proves itself - pip is the 0.1.0 distribution channel.
