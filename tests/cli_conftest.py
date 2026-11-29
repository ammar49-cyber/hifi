"""CLI fixtures: run python -m hifi as the real user would."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture()
def hifi(tmp_path: Path):
    """Callable that runs the hifi CLI in a scratch directory."""

    def run(*args, cwd=None, check=True):
        return subprocess.run(
            [sys.executable, "-m", "hifi", *args],
            cwd=cwd or tmp_path, check=check,
            capture_output=True, text=True,
        )

    return run