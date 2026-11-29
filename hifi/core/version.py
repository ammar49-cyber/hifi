"""hifi.core.version - version handling.

One source of truth: hifi/__init__.py's __version__. Everything else
- the updater, the CLI flag, installers - reads it through here.
"""

from __future__ import annotations

from hifi import __version__


def current_version() -> str:
    """The installed hifi version string, e.g. '0.1.0'."""
    return __version__


def parse_version(text: str) -> tuple:
    """Parse 'v0.1.0' or '0.1.0' into a comparable tuple (0, 1, 0).

    Pre-release suffixes compare LOWER than the release they attach to,
    matching the ecosystem convention: 0.1.0-dev < 0.1.0.
    """
    text = text.strip().lstrip("vV")
    if "-" in text:
        core, _, suffix = text.partition("-")
    else:
        core, suffix = text, ""

    parts = []
    for chunk in core.split("."):
        digits = ""
        for ch in chunk:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)

    while len(parts) < 3:
        parts.append(0)

    if suffix:
        # any suffix sorts before the plain release
        return tuple(parts) + (-1, suffix)
    return tuple(parts) + (0, "")