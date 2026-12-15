"""Per-project javac classpaths.

The BW install exposes ~3,000 jars/folders. javac pays roughly 5 ms for every
classpath entry on every invocation (about 17 s per project with the full list),
yet a generated bundle loads fewer than 20 of them. This module picks the
entries a project needs:

1. ``build_index`` records, once per install, which entries provide which Java
   package (cached by the caller).
2. ``source_packages`` collects the packages a project's sources refer to.
3. ``Selector`` turns those into a classpath and, when javac reports something
   missing (a supertype in a package nobody imports, for example), grows the
   selection from the error text. The caller falls back to the full classpath
   when that does not converge, so a narrow guess can only cost time, never
   correctness.
"""

from __future__ import annotations

import os
import re
import zipfile
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+?)(?:\.\*)?\s*;", re.MULTILINE)
# Fully qualified names used inline, without an import.
_INLINE = re.compile(r"\b((?:org|com|net|io|javax|jakarta)\.[a-z]\w*(?:\.[a-z]\w*)*)\.[A-Z]\w*")

# javac diagnostics that name something missing from the classpath.
_MISSING_PACKAGE = re.compile(r"package ([\w.]+) does not exist")
_MISSING_CLASS = re.compile(r"(?:class file for|cannot access|bad class file:.*?\n.*?class file for) ([\w.$]+)")
_MISSING_SYMBOL_PKG = re.compile(r"symbol:\s+class (\w+)")


def _entry_packages(entry: str) -> set[str]:
    """Java packages that have at least one class in a jar or class folder."""
    found: set[str] = set()
    path = Path(entry)
    try:
        if path.is_dir():
            for root, _dirs, files in os.walk(path):
                if any(f.endswith(".class") for f in files):
                    rel = Path(root).relative_to(path).as_posix()
                    if rel and rel != ".":
                        found.add(rel.replace("/", "."))
        elif path.is_file():
            with zipfile.ZipFile(path) as zf:
                for name in zf.namelist():
                    if name.endswith(".class") and "/" in name and not name.startswith("META-INF/"):
                        found.add(name.rsplit("/", 1)[0].replace("/", "."))
    except (OSError, zipfile.BadZipFile):
        pass
    return found


def build_index(entries: list[str], workers: int = 8) -> dict[str, list[int]]:
    """Map each Java package to the (ordered) classpath indices that provide it."""
    index: dict[str, list[int]] = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for i, packages in enumerate(pool.map(_entry_packages, entries)):
            for package in packages:
                index.setdefault(package, []).append(i)
    return index


def source_packages(sources: Iterable[Path | str]) -> set[str]:
    """Dotted names a project's sources import or spell out in full.

    These can be classes, nested classes or packages; ``Selector`` resolves
    each to the longest prefix that is a known package.
    """
    names: set[str] = set()
    for source in sources:
        try:
            text = Path(source).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        names.update(_IMPORT.findall(text))
        names.update(_INLINE.findall(text))
    return names


class Selector:
    """Choose classpath entries for a project from the package index."""

    def __init__(self, entries: list[str], index: dict[str, list[int]],
                 identity: Callable[[str], str] | None = None):
        self.entries = entries
        self.index = index
        self._identity = identity or (lambda entry: Path(entry).name)

    def resolve(self, dotted: str) -> str | None:
        """Longest prefix of ``dotted`` that is a package present in the index."""
        parts = dotted.split(".")
        for end in range(len(parts), 0, -1):
            package = ".".join(parts[:end])
            if package in self.index:
                return package
        return None

    def add(self, chosen: set[int], names: Iterable[str]) -> set[int]:
        """Add the entries providing ``names``; returns the indices that are new.

        Several versions of one bundle can sit on the classpath (newest first);
        only the first of each is taken, as javac would resolve a class from it.
        """
        new: set[int] = set()
        have = {self._identity(self.entries[i]) for i in chosen}
        for dotted in names:
            package = self.resolve(dotted)
            if package is None:
                continue
            for i in self.index[package]:
                ident = self._identity(self.entries[i])
                if i in chosen or ident in have:
                    continue
                chosen.add(i)
                new.add(i)
                have.add(ident)
        return new

    def initial(self, names: Iterable[str]) -> set[int]:
        chosen: set[int] = set()
        self.add(chosen, names)
        return chosen

    def classpath(self, chosen: set[int]) -> list[str]:
        """The chosen entries in the original classpath order (hotfix first)."""
        return [self.entries[i] for i in sorted(chosen)]

    def missing_from_errors(self, output: str) -> list[str]:
        """Dotted names javac says it could not find, taken from its diagnostics."""
        names = list(_MISSING_PACKAGE.findall(output))
        names += [m.rstrip(".") for m in _MISSING_CLASS.findall(output)]
        return names
