"""Filesystem helpers that tolerate transient Windows locking."""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

_RETRIES = 8
_DELAY = 0.05


def _retry(action, *, retries: int = _RETRIES, delay: float = _DELAY):
    """Run ``action``; retry on PermissionError with a growing back-off.

    On Windows, antivirus/indexer handles on freshly written files make
    directory renames fail intermittently with ``WinError 5``/``32``.
    """
    last: PermissionError | None = None
    for attempt in range(retries):
        try:
            return action()
        except PermissionError as exc:
            last = exc
            time.sleep(delay * (attempt + 1))
    assert last is not None
    raise last


def rename(src: Path, dst: Path) -> None:
    """Rename a file or directory, retrying transient permission errors.

    If the rename keeps failing (a handle that never goes away), fall back to
    copy-then-delete, which does not need exclusive access to the source dir.
    """
    src, dst = Path(src), Path(dst)
    try:
        _retry(lambda: os.rename(src, dst))
        return
    except PermissionError:
        if not src.is_dir():
            raise
    shutil.copytree(src, dst)
    _retry(lambda: shutil.rmtree(src))


def move(src: Path, dst: Path) -> None:
    """``shutil.move`` with the same retry behaviour."""
    _retry(lambda: shutil.move(str(src), str(dst)))


def rmtree(path: Path) -> None:
    """``shutil.rmtree`` that retries transient Windows permission errors."""
    _retry(lambda: shutil.rmtree(path))
