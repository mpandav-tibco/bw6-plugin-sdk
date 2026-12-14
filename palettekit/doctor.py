"""Environment checks for a BusinessWorks installation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .bwinstall import bw_dir, link_location, studio_dir


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


def _find_executable(directory: Path, name: str) -> Path | None:
    """Locate ``name`` in ``directory`` honouring Windows executable suffixes."""
    for suffix in ("", ".exe", ".bat", ".cmd"):
        candidate = directory / f"{name}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def _find_jre_bin(bw_home: Path, name: str) -> Path | None:
    candidates = [
        bw_home / "tibcojre64" / "17" / "Contents" / "Home" / "bin" / name,
        bw_home / "tibcojre64" / "11" / "Contents" / "Home" / "bin" / name,
        bw_home / "tibcojre64" / "17" / "bin" / name,
        bw_home / "tibcojre64" / "11" / "bin" / name,
        bw_home / "tibcojre64" / "17" / "bin" / f"{name}.exe",
        bw_home / "tibcojre64" / "11" / "bin" / f"{name}.exe",
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def run(bw_home: Path) -> tuple[list[Check], list[Check]]:
    """Return (passed, failed) checks."""
    passed: list[Check] = []
    failed: list[Check] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        check = Check(name, ok, detail)
        (passed if ok else failed).append(check)

    try:
        bw = bw_dir(bw_home)
        add("BusinessWorks installation", True, str(bw))
    except SystemExit as e:
        add("BusinessWorks installation", False, str(e))
        bw = None

    try:
        studio = studio_dir(bw_home)
        add("Business Studio installation", True, str(studio))
    except SystemExit as e:
        add("Business Studio installation", False, str(e))
        studio = None

    java = _find_jre_bin(bw_home, "java")
    javac = _find_jre_bin(bw_home, "javac")
    add("Bundled JRE java", java is not None, str(java) if java else "not found under tibcojre64/11 or 17")
    add("Bundled JRE javac", javac is not None, str(javac) if javac else "not found under tibcojre64/11 or 17")

    p2_dir = bw_home / "tools" / "p2director" / "eclipse" / "plugins"
    launcher = sorted(p2_dir.glob("org.eclipse.equinox.launcher_*.jar")) if p2_dir.exists() else []
    add("p2 director launcher", bool(launcher), str(launcher[-1]) if launcher else str(p2_dir))

    if bw is not None:
        for rel in ("system/shared", "system/hotfix/shared", "scripts/build.xml"):
            path = bw / rel
            add(f"BW {rel}", path.exists(), str(path))
        bwdesign = _find_executable(bw / "bin", "bwdesign")
        add("BW bin/bwdesign", bwdesign is not None,
            str(bwdesign) if bwdesign else str(bw / "bin" / "bwdesign"))

    if studio is not None:
        from .bwinstall import studio_profile_name
        name = studio_profile_name(bw_home)
        profile = (bw_home / "eclipse-platform" / "bundlepool" / "1.0"
                   / "org.eclipse.equinox.p2.engine" / "profileRegistry"
                   / f"{name}.profile")
        add("Studio p2 profile", profile.is_dir(), str(profile))

    if bw is not None:
        links = bw / "ext" / "palettes"
        add("Palette link directory", links.is_dir(), str(links))
        if links.is_dir():
            for link in sorted(links.glob("*.link")):
                props = dict(
                    line.split("=", 1) for line in link.read_text().splitlines() if "=" in line
                )
                target = link_location(props.get("location", ""))
                add(f"Palette link {link.name}", target.is_dir(), str(target))
                if target.is_dir():
                    add(f"  bwextension.ini in {link.stem}",
                        (target / "lib" / "bwextension.ini").is_file(),
                        str(target / "lib" / "bwextension.ini"))

    return passed, failed
