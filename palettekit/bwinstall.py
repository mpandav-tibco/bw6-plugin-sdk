"""Locate the BusinessWorks installation inside a TIBCO home."""

from __future__ import annotations

from pathlib import Path


def _version_key(p: Path):
    parts = []
    for x in p.name.split('.'):
        try:
            parts.append((0, int(x)))
        except ValueError:
            parts.append((1, x))
    return parts


def bw_dir(bw_home: Path) -> Path:
    """Return the BusinessWorks product directory (auto-detected, any 6.x/installed version)."""
    bw_root = bw_home / "bw"
    candidates = [p for p in bw_root.glob("*") if p.is_dir() and (p / "system").is_dir()]
    if not candidates:
        # fallback: any version-like dir
        candidates = [p for p in bw_root.glob("*.*") if p.is_dir()]
    candidates = sorted(candidates, key=_version_key)
    if not candidates:
        raise SystemExit(f"no BusinessWorks installation found under {bw_home}/bw")
    return candidates[-1]


def studio_dir(bw_home: Path) -> Path:
    studio_root = bw_home / "studio"
    candidates = [p for p in studio_root.glob("*") if p.is_dir() and ((p / "eclipse").is_dir() or any((c/"eclipse").is_dir() for c in p.iterdir() if c.is_dir()))]
    if not candidates:
        candidates = [p for p in studio_root.glob("*.*") if p.is_dir()]
    candidates = sorted(candidates, key=_version_key)
    if not candidates:
        raise SystemExit(f"no Business Studio installation found under {bw_home}/studio")
    eclipse = candidates[-1] / "eclipse"
    if eclipse.is_dir():
        return eclipse
    # fallback: find any eclipse dir under the detected studio version
    for child in sorted(candidates[-1].iterdir()):
        if (child / "eclipse").is_dir():
            return child / "eclipse"
    return candidates[-1]


def studio_profile_name(bw_home: Path) -> str:
    """Detect the Studio p2 profile name (auto-detected from p2 profileRegistry)."""
    registry = (bw_home / "eclipse-platform" / "bundlepool" / "1.0"
                / "org.eclipse.equinox.p2.engine" / "profileRegistry")
    if registry.is_dir():
        profiles = sorted(p for p in registry.glob("TIBCOBusinessStudio-*.profile") if p.is_dir())
        if profiles:
            return profiles[-1].name.removesuffix(".profile")
    # fallback based on detected studio version (no hardcoded version)
    studio = bw_home / "studio"
    if studio.is_dir():
        versions = sorted((p.name for p in studio.glob("*") if p.is_dir() and (p / "eclipse").is_dir()), key=lambda n: _version_key(Path(n)))
        if versions:
            major = versions[-1].split(".")[0]
            minor = versions[-1].split(".")[1] if "." in versions[-1] else "0"
            return f"TIBCOBusinessStudio-{major}.{minor}"
    raise SystemExit(
        f"[palettekit] could not auto-detect Studio p2 profile under {bw_home}. "
        "Expected eclipse-platform/bundlepool/1.0/org.eclipse.equinox.p2.engine/profileRegistry/TIBCOBusinessStudio-*.profile"
    )


def link_location(value: str) -> Path:
    """Turn a ``.link`` ``location=`` value (a file URL) into a local path.

    Handles ``file:/opt/x``, ``file:///opt/x`` and Windows ``file:///C:/x``
    (where a naive ``replace("file:", "")`` leaves ``///C:/x``).
    """
    from urllib.parse import unquote, urlparse

    value = value.strip()
    if not value.lower().startswith("file:"):
        return Path(value)
    path = unquote(urlparse(value).path)
    # "/C:/tibco/x" -> "C:/tibco/x"
    if len(path) >= 3 and path[0] == "/" and path[2] == ":" and path[1].isalpha():
        path = path[1:]
    return Path(path)
