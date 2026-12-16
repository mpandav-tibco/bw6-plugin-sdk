"""Filesystem helpers that tolerate transient Windows locking."""

from __future__ import annotations

import os
import shutil
import stat
import sys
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
    try:
        rmtree(src)
    except PermissionError:
        # Do not leave two copies behind: the caller would see duplicates.
        rmtree(dst)
        raise


def move(src: Path, dst: Path) -> None:
    """``shutil.move`` with the same retry behaviour."""
    _retry(lambda: shutil.move(str(src), str(dst)))


def replace_path(src: Path, dst: Path) -> None:
    """Atomically replace ``dst`` with ``src``, retrying transient locks.

    Like ``Path.replace``/``os.replace`` (unlike :func:`rename`): an existing
    file ``dst`` is overwritten. Used for palette/link swaps where the
    destination may already exist; a persistent ``PermissionError`` is
    re-raised unchanged (no copy fallback) so callers can roll back.
    """
    src, dst = Path(src), Path(dst)
    _retry(lambda: src.replace(dst))


def _clear_readonly(func, path, _exc_info) -> None:
    """``rmtree`` error handler: drop the read-only bit and retry once."""
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        raise PermissionError(f"cannot remove {path}") from None


def rmtree(path: Path) -> None:
    """``shutil.rmtree`` that clears read-only files and retries transient
    Windows permission errors."""
    if sys.version_info >= (3, 12):
        _retry(lambda: shutil.rmtree(path, onexc=_clear_readonly))
    else:
        _retry(lambda: shutil.rmtree(path, onerror=_clear_readonly))
