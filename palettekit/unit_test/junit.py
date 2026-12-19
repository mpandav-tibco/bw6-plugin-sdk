"""Locate the JUnit 5 jars shipped with a BusinessWorks installation."""

from __future__ import annotations

from pathlib import Path

from .. import build as buildmod
from ..errors import PaletteKitError

# ---------------------------------------------------------------------------
# JUnit jars shipped with BW
# ---------------------------------------------------------------------------

_JUNIT_SLOTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("junit-jupiter-api", ("junit-jupiter-api_*.jar",)),
    ("junit-jupiter-engine", ("junit-jupiter-engine_*.jar",)),
    ("junit-platform-commons", ("junit-platform-commons_*.jar",)),
    ("junit-platform-engine", ("junit-platform-engine_*.jar",)),
    ("junit-platform-launcher", ("junit-platform-launcher_*.jar",)),
    ("opentest4j", ("org.opentest4j_*.jar", "opentest4j*.jar")),
)
_APIGUARDIAN_PATTERNS = ("org.apiguardian.api_*.jar", "org.apiguardian_*.jar", "apiguardian*.jar")


def _newest_jar(patterns: tuple[str, ...], roots: list[Path]) -> Path | None:
    for root in roots:
        found: list[Path] = []
        for pattern in patterns:
            found.extend(root.glob(pattern))
        if found:
            return sorted(found, key=lambda p: (buildmod._jar_identity(p)[1], str(p)), reverse=True)[0]
    return None


def _jar_for_slot(label: str, patterns: tuple[str, ...], roots: list[Path],
                  bw_home: Path) -> Path | None:
    jar = _newest_jar(patterns, roots) or _newest_jar(patterns, [bw_home])
    if jar is not None or label == "opentest4j":
        return jar
    # last resort: a recursive search (only reached in odd layouts)
    candidates = [p for pat in patterns for p in bw_home.rglob(pat)]
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: (buildmod._jar_identity(p)[1], str(p)), reverse=True)[0]


def _junit_roots(bw_home: Path) -> list[Path]:
    touchpoint = (bw_home / "eclipse-platform" / "bundlepool" / "1.0"
                  / "org.eclipse.equinox.p2.touchpoint.eclipse" / "plugins")
    return [touchpoint, bw_home / "p2repos" / "plugins"]


def find_junit_jars(bw_home: Path) -> list[Path]:
    """Locate the JUnit 5 jars shipped with a BW installation.

    Raises ``PaletteKitError`` with an actionable message when a required
    jar is missing, instead of letting javac/java fail obscurely later.
    """
    bw_home = Path(bw_home)
    roots = _junit_roots(bw_home)
    jars: list[Path] = []
    missing: list[str] = []
    for label, patterns in _JUNIT_SLOTS:
        jar = _jar_for_slot(label, patterns, roots, bw_home)
        if jar is None:
            missing.append(f"{label} ({'|'.join(patterns)})")
        else:
            jars.append(jar)
    extra = _newest_jar(_APIGUARDIAN_PATTERNS, roots)
    if extra is not None:
        jars.append(extra)
    if missing:
        raise PaletteKitError(
            "JUnit 5 jars not found under " + str(bw_home)
            + ": missing " + ", ".join(missing) + ". Pass --bw-home (or set BW_HOME) "
            "pointing at a BusinessWorks installation that ships JUnit 5 "
            "(junit-jupiter-*/junit-platform-* under "
            "eclipse-platform/bundlepool/1.0/org.eclipse.equinox.p2.touchpoint.eclipse/plugins).")
    return jars
