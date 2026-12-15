"""Pre-flight checks for generated workspaces and assembled palettes."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

BINARY_SUFFIXES = {".png", ".gif", ".jpg", ".jpeg", ".jar", ".class", ".zip", ".ico"}


def _read(path: Path) -> str:
    return path.read_text(errors="surrogateescape")


def verify_workspace(workspace: Path) -> None:
    """Fail fast on the mistakes that cost us debugging time earlier.

    One directory walk, one read per text file, one parse per XML/ecore file.
    """
    problems: list[str] = []

    files = [p for p in workspace.rglob("*") if p.is_file()]
    texts: dict[Path, str] = {}

    def text(path: Path) -> str:
        if path not in texts:
            texts[path] = _read(path)
        return texts[path]

    # 1. no unresolved template placeholders or .qualifier values
    for path in files:
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            body = text(path)
        except OSError:
            continue
        if "@@" in body:
            problems.append(f"unresolved placeholder in {path}")
        if ".qualifier" in body:
            problems.append(f"unresolved .qualifier in {path}")

    # 2. no duplicate global XSD elements
    for xsd in (p for p in files if p.suffix == ".xsd"):
        try:
            root = ET.parse(xsd).getroot()
        except (OSError, ET.ParseError) as e:
            problems.append(f"invalid XSD {xsd}: {e}")
            continue
        names = [name for e in root if e.tag.endswith("element") and (name := e.get("name"))]
        dupes = {n for n in names if names.count(n) > 1}
        if dupes:
            problems.append(f"duplicate global XSD element(s) {sorted(dupes)} in {xsd}")

    # 3. SCR components: factory prefix and implementation class
    for comp in (p for p in files if p.parent.name == "OSGI-INF" and p.suffix == ".xml"):
        try:
            root = ET.parse(comp).getroot()
        except (OSError, ET.ParseError) as e:
            problems.append(f"invalid component XML {comp}: {e}")
            continue
        factory = root.get("factory")
        if factory and not (
            factory.startswith("com.tibco.bw.palette.") or factory.startswith("bw.palette.")
        ):
            problems.append(
                f"SCR factory '{factory}' in {comp} will not match the BW ActivityManager "
                "filter (must start with com.tibco.bw.palette. or bw.palette.)"
            )
        impl = root.find("implementation")
        impl_class = impl.get("class") if impl is not None else None
        if impl_class:
            bundle = comp.parent.parent
            rel = impl_class.replace(".", "/")
            source = any((bundle / root / (rel + ".java")).is_file()
                         for root in ("src", "src-custom"))
            if not source and not (bundle / (rel + ".class")).is_file():
                problems.append(
                    f"SCR component {comp} references {impl_class} but the class is not in {bundle}"
                )

    # 4. ActivityTypeConfigEMF must point at a real ecore class/package
    ecore_texts = [text(p) for p in files if p.suffix == ".ecore"]
    for plugin_xml in (p for p in files if p.name == "plugin.xml"):
        try:
            root = ET.parse(plugin_xml).getroot()
        except (OSError, ET.ParseError) as e:
            problems.append(f"invalid plugin.xml {plugin_xml}: {e}")
            continue
        for cfg in root.iter("config"):
            eclass = cfg.get("eClassName")
            nsuri = cfg.get("ePackageNSURI")
            if not eclass:
                continue
            found = any(
                (not nsuri or nsuri in body) and f'name="{eclass}"' in body
                for body in ecore_texts
            )
            if not found:
                problems.append(
                    f"ActivityTypeConfigEMF in {plugin_xml} references {nsuri}#{eclass} "
                    "but no matching ecore class was found"
                )

    # 5. no unresolved .qualifier (should be finalized before verify)
    for p in files:
        if p.suffix.lower() in {".png", ".jar", ".class"}:
            continue
        body = text(p)
        if ".qualifier" in body:
            problems.append(f"unresolved .qualifier in {p}")

    # 6. basic bundle structure
    for project in workspace.iterdir():
        if not project.is_dir():
            continue
        is_feature = ".feature" in project.name
        mf = project / "META-INF" / "MANIFEST.MF"
        if mf.is_file():
            body = text(mf)
            if "Bundle-SymbolicName:" not in body:
                problems.append(f"missing Bundle-SymbolicName in {mf}")
            if "Bundle-Version:" not in body:
                problems.append(f"missing Bundle-Version in {mf}")
        if not is_feature and (project.name.endswith('.design') or '.design.' in project.name) \
                and not (project / 'plugin.xml').is_file():
            problems.append(f"missing plugin.xml in design project {project}")
        if not is_feature and (project.name.endswith('.runtime') or '.runtime.' in project.name) \
                and not any((project / 'OSGI-INF').glob('*.xml')):
            problems.append(f"missing OSGI-INF component descriptor in runtime project {project}")

    if problems:
        raise SystemExit("[palettekit] verification failed:\n - " + "\n - ".join(problems))
    print("[palettekit] workspace verification passed")


def verify_palette(palette: Path) -> None:
    problems: list[str] = []
    if not (palette / "lib" / "bwextension.ini").is_file():
        problems.append("lib/bwextension.ini is missing (Studio will not load the palette)")
    runtime_plugins = list((palette / "runtime" / "plugins").glob("*.jar"))
    if not any(re.search(r"\.model[._]", p.name) for p in runtime_plugins):
        problems.append("runtime/plugins does not contain the model bundle")
    if not any(re.search(r"\.runtime[._]", p.name) for p in runtime_plugins):
        problems.append("runtime/plugins does not contain the runtime bundle")
    if not list((palette / "p2repos" / "features").glob("*.jar")):
        problems.append("p2repos/features is empty")
    if problems:
        raise SystemExit("[palettekit] palette verification failed:\n - " + "\n - ".join(problems))
    print("[palettekit] palette verification passed")
