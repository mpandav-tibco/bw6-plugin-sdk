"""BW installation and environment helpers shared by the tests.

The suite must give the same result whether ``BW_HOME`` is unset, names a real
BusinessWorks installation, or names nothing at all. A BW-dependent test
either runs against a usable install or skips with a precise reason; it never
fails because of the environment it happens to run in.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from unittest import mock

from palettekit import build as buildmod


def _version_key(path: Path):
    parts = []
    for part in path.name.split("."):
        try:
            parts.append((0, int(part)))
        except ValueError:
            parts.append((1, part))
    return parts


def _is_bw_home(home: Path) -> bool:
    root = home / "bw"
    return root.is_dir() and any(
        p.is_dir() and (p / "system").is_dir() for p in root.iterdir())


def bw_home() -> Path | None:
    """A usable BW installation, or None.

    An explicit ``BW_HOME`` wins even when it is wrong: pointing it at a bogus
    path makes BW-dependent tests skip rather than silently using another
    install. Without it, the newest install under ``~/tibco_home/bw6`` is used.
    """
    env = os.environ.get("BW_HOME")
    if env:
        home = Path(env).expanduser()
        return home if _is_bw_home(home) else None
    root = Path.home() / "tibco_home" / "bw6"
    if not root.is_dir():
        return None
    versions = sorted((p for p in root.iterdir() if p.is_dir() and _is_bw_home(p)),
                      key=_version_key)
    return versions[-1] if versions else None


@contextmanager
def clean_env(**values):
    """Patch ``os.environ`` without any ``BW_*`` or ``PALETTEKIT_*`` variable.

    Tests that assert on environment fallbacks must not change result with the
    developer's shell. Pass ``values`` to set variables explicitly for the block.
    """
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("BW_", "PALETTEKIT_"))}
    env.update(values)
    with mock.patch.dict(os.environ, env, clear=True):
        yield


@lru_cache(maxsize=None)
def compile_classpath(home: str) -> tuple[str, ...]:
    """The classpath the product's own build uses for this install.

    Empty when javac is unavailable, so callers can skip compilation tests.
    """
    if not shutil.which("javac"):
        return ()
    return tuple(buildmod._classpath(Path(home)))


@lru_cache(maxsize=None)
def _package_index(home: str) -> dict[str, list[int]]:
    classpath = compile_classpath(home)
    if not classpath:
        return {}
    return buildmod._package_index(Path(home), list(classpath))


def _has_class(entry: str, package: str, simple: str) -> bool:
    relative = package.replace(".", "/") + "/" + simple + ".class"
    path = Path(entry)
    if path.is_dir():
        return (path / relative).is_file()
    try:
        with zipfile.ZipFile(path) as archive:
            return relative in archive.namelist()
    except (OSError, zipfile.BadZipFile):
        return False


def missing_classes(home: str, names) -> list[str]:
    """Dotted class names that the install's build classpath does not provide."""
    index = _package_index(home)
    classpath = compile_classpath(home)
    missing = []
    for name in names:
        package, _, simple = name.rpartition(".")
        if not any(_has_class(classpath[i], package, simple)
                   for i in index.get(package, ())):
            missing.append(name)
    return missing


def require_classes(test: unittest.TestCase, names, home: Path | None = None) -> list[str]:
    """Skip ``test`` unless the install can compile sources that need ``names``.

    Returns the classpath to compile with.
    """
    home = home or bw_home()
    if home is None:
        test.skipTest("needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    classpath = list(compile_classpath(str(home)))
    if not classpath:
        test.skipTest("needs javac on PATH")
    missing = missing_classes(str(home), names)
    if missing:
        test.skipTest(f"BW install at {home} lacks {', '.join(missing)}")
    return classpath


def javac_run(out: Path, classpath, sources) -> subprocess.CompletedProcess:
    """Run javac through an ``@argfile``.

    The BW build classpath has thousands of entries; passed on the command line
    it exceeds the Windows limit (``WinError 206``). Argument files have no such
    limit, and quoted values take backslash escapes.
    """
    def quote(value) -> str:
        return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'

    lines = ["-d", quote(out), "-cp", quote(os.pathsep.join(classpath))]
    lines += [quote(source) for source in sources]
    with tempfile.TemporaryDirectory() as td:
        argfile = Path(td) / "javac.args"
        argfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return subprocess.run(["javac", f"@{argfile}"], capture_output=True, text=True)
