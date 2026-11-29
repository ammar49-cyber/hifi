"""tools.bump-version — single source of truth for hifi's version.

Usage:  python3 tools/bump_version.py 0.1.0

Updates every file that carries the version string, so release day never
relies on hand-editing (see docs/release-plan.md, Versioning rules).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (relative path, pattern, group index of the version)
VERSION_SITES: list[tuple[str, str]] = [
    (str(Path("hifi") / "__init__.py"), r'__version__ = "([^"]+)"'),
    ("pyproject.toml", r'^version = "([^"]+)"'),
]


def read_version() -> str:
    init = (ROOT / "hifi" / "__init__.py").read_text()
    m = re.search(r'__version__ = "([^"]+)"', init)
    if not m:
        raise SystemExit("version not found in hifi/__init__.py")
    return m.group(1)


def write_version(new: str) -> None:
    for rel, pattern in VERSION_SITES:
        path = ROOT / rel
        text = path.read_text()
        updated, n = re.subn(pattern, lambda m: m.group(0).replace(m.group(1), new), text, count=1)
        if n != 1:
            raise SystemExit(f"pattern not found in {rel}: {pattern}")
        path.write_text(updated)
        print(f"updated {rel}: -> {new}")


def main(argv: list[str]) -> int:
    if len(argv) == 2:
        new = argv[1]
        if not re.fullmatch(r"\d+\.\d+\.\d+(-[\w.]+)?", new):
            raise SystemExit(f"not a valid semver-ish version: {new}")
        write_version(new)
    elif len(argv) == 1:
        print(f"hifi version: {read_version()}")
    else:
        raise SystemExit("usage: bump_version.py [<new-version>]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))