"""hifi.core.fs — safe filesystem primitives.

Reproduces: the write-discipline git relies on: atomic writes (write to
temp, rename into place), read-only object files (0444), and crash-safe
directory creation. hifi uses these everywhere it touches .git/.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

# object files are written read-only, exactly like git
OBJECT_FILE_MODE = 0o444
OBJECT_DIR_MODE = 0o777  # git relies on umask here; we do the same


def atomic_write(path: Path, data: bytes, mode: int | None = None) -> None:
    """Write bytes to `path` atomically: temp file in the same directory,
    then rename. A crash can never leave a half-written target file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)  # atomic on POSIX and Windows
    except BaseException:
        tmp.unlink(missing_ok=True)  # never leave temp litter
        raise


def ensure_dir(path: Path) -> Path:
    """mkdir -p that returns the path; existing dirs are fine."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def set_readonly(path: Path) -> None:
    os.chmod(path, OBJECT_FILE_MODE)


def write_object_file(path: Path, data: bytes) -> None:
    """Object-file write: atomic + read-only mode, matching git's loose writer."""
    atomic_write(path, data, mode=OBJECT_FILE_MODE)