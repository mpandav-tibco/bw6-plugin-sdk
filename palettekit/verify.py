"""Pre-flight checks for generated workspaces and assembled palettes."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import output

BINARY_SUFFIXES = {".png", ".gif", ".jpg", ".jpeg", ".jar", ".class", ".zip", ".ico"}


def _read(path: Path) -> str:
    return path.read_text(errors="surrogateescape")


class _TextCache:
    """One read per text file, shared by every check."""

    def __init__(self) -> None:
        self._texts: dict[Path, str] = {}

    def read(self, path: Path) -> str:
        if path not in self._texts:
            self._texts[path] = _read(path)
        return self._texts[path]


@dataclass
class _WorkspaceContext:
    workspace: Path
    files: list[Path]
    texts: _TextCache


def _check_unresolved_content(ctx: _WorkspaceContext) -> list[str]:
    """Check 1: no unresolved template placeholders or .qualifier values."""
    problems: list[str] = []
    for path in ctx.files:
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            body = ctx.texts.read(path)
        except OSError:
            continue
        if "@@" in body:
            problems.append(f"unresolved placeholder in {path}")
        if ".qualifier" in body:
            problems.append(f"unresolved .qualifier in {path}")
    return problems


def _xsd_duplicate_problems(xsd: Path, root: ET.Element) -> list[str]:
    names = [name for e in root if e.tag.endswith("element") and (name := e.get("name"))]
    dupes = {n for n in names if names.count(n) > 1}
    if not dupes:
        return []
    return [f"duplicate global XSD element(s) {sorted(dupes)} in {xsd}"]


def _check_xsd_elements(ctx: _WorkspaceContext) -> list[str]:
    """Check 2: no duplicate global XSD elements."""
    problems: list[str] = []
    for xsd in (p for p in ctx.files if p.suffix == ".xsd"):
        try:
            root = ET.parse(xsd).getroot()
        except (OSError, ET.ParseError) as e:
            problems.append(f"invalid XSD {xsd}: {e}")
            continue
        problems.extend(_xsd_duplicate_problems(xsd, root))
    return problems


def _scr_factory_problems(comp: Path, root: ET.Element) -> list[str]:
    factory = root.get("factory")
    if not factory:
        return []
    if factory.startswith("com.tibco.bw.palette.") or factory.startswith("bw.palette."):
        return []
    return [
        f"SCR factory '{factory}' in {comp} will not match the BW ActivityManager "
        "filter (must start with com.tibco.bw.palette. or bw.palette.)"
    ]


def _scr_class_exists(bundle: Path, impl_class: str) -> bool:
    rel = impl_class.replace(".", "/")
    source = any((bundle / root / (rel + ".java")).is_file()
                 for root in ("src", "src-custom"))
    return source or (bundle / (rel + ".class")).is_file()


def _scr_implementation_problems(comp: Path, root: ET.Element) -> list[str]:
    impl = root.find("implementation")
    impl_class = impl.get("class") if impl is not None else None
    if not impl_class:
        return []
    bundle = comp.parent.parent
    if _scr_class_exists(bundle, impl_class):
        return []
    return [f"SCR component {comp} references {impl_class} but the class is not in {bundle}"]


def _check_scr_components(ctx: _WorkspaceContext) -> list[str]:
    """Check 3: SCR components need a good factory prefix and a real class."""
    problems: list[str] = []
    for comp in (p for p in ctx.files if p.parent.name == "OSGI-INF" and p.suffix == ".xml"):
        try:
            root = ET.parse(comp).getroot()
        except (OSError, ET.ParseError) as e:
            problems.append(f"invalid component XML {comp}: {e}")
            continue
        problems.extend(_scr_factory_problems(comp, root))
        problems.extend(_scr_implementation_problems(comp, root))
    return problems


def _ecore_class_found(eclass: str, nsuri: str | None, ecore_texts: list[str]) -> bool:
    return any(
        (not nsuri or nsuri in body) and f'name="{eclass}"' in body
        for body in ecore_texts
    )


def _plugin_config_problems(
    plugin_xml: Path, root: ET.Element, ecore_texts: list[str],
) -> list[str]:
    problems: list[str] = []
    for cfg in root.iter("config"):
        eclass = cfg.get("eClassName")
        nsuri = cfg.get("ePackageNSURI")
        if not eclass:
            continue
        if _ecore_class_found(eclass, nsuri, ecore_texts):
            continue
        problems.append(
            f"ActivityTypeConfigEMF in {plugin_xml} references {nsuri}#{eclass} "
            "but no matching ecore class was found"
        )
    return problems


def _check_ecore_references(ctx: _WorkspaceContext) -> list[str]:
    """Check 4: ActivityTypeConfigEMF must point at a real ecore class/package."""
    ecore_texts = [ctx.texts.read(p) for p in ctx.files if p.suffix == ".ecore"]
    problems: list[str] = []
    for plugin_xml in (p for p in ctx.files if p.name == "plugin.xml"):
        try:
            root = ET.parse(plugin_xml).getroot()
        except (OSError, ET.ParseError) as e:
            problems.append(f"invalid plugin.xml {plugin_xml}: {e}")
            continue
        problems.extend(_plugin_config_problems(plugin_xml, root, ecore_texts))
    return problems


def _check_qualifier_again(ctx: _WorkspaceContext) -> list[str]:
    """Check 5: no unresolved .qualifier (should be finalized before verify)."""
    problems: list[str] = []
    for p in ctx.files:
        if p.suffix.lower() in {".png", ".jar", ".class"}:
            continue
        body = ctx.texts.read(p)
        if ".qualifier" in body:
            problems.append(f"unresolved .qualifier in {p}")
    return problems


def _manifest_problems(mf: Path, texts: _TextCache) -> list[str]:
    body = texts.read(mf)
    problems: list[str] = []
    if "Bundle-SymbolicName:" not in body:
        problems.append(f"missing Bundle-SymbolicName in {mf}")
    if "Bundle-Version:" not in body:
        problems.append(f"missing Bundle-Version in {mf}")
    return problems


def _missing_plugin_xml_problem(project: Path, is_feature: bool) -> list[str]:
    if is_feature:
        return []
    if not (project.name.endswith('.design') or '.design.' in project.name):
        return []
    if (project / 'plugin.xml').is_file():
        return []
    return [f"missing plugin.xml in design project {project}"]


def _missing_osgi_descriptor_problem(project: Path, is_feature: bool) -> list[str]:
    if is_feature:
        return []
    if not (project.name.endswith('.runtime') or '.runtime.' in project.name):
        return []
    if any((project / 'OSGI-INF').glob('*.xml')):
        return []
    return [f"missing OSGI-INF component descriptor in runtime project {project}"]


def _project_problems(project: Path, texts: _TextCache) -> list[str]:
    problems: list[str] = []
    mf = project / "META-INF" / "MANIFEST.MF"
    if mf.is_file():
        problems.extend(_manifest_problems(mf, texts))
    is_feature = ".feature" in project.name
    problems.extend(_missing_plugin_xml_problem(project, is_feature))
    problems.extend(_missing_osgi_descriptor_problem(project, is_feature))
    return problems


def _check_bundle_structure(ctx: _WorkspaceContext) -> list[str]:
    """Check 6: basic bundle structure."""
    problems: list[str] = []
    for project in ctx.workspace.iterdir():
        if not project.is_dir():
            continue
        problems.extend(_project_problems(project, ctx.texts))
    return problems


def _check_help_doc_url(ctx: _WorkspaceContext) -> list[str]:
    """Check 7: the BWContextHelp palette-doc URL token must be finalized."""
    problems: list[str] = []
    for p in ctx.files:
        if p.suffix.lower() in BINARY_SUFFIXES:
            continue
        if "@@BW_PALETTE_DOC_URL@@" in ctx.texts.read(p):
            problems.append(
                f"unresolved BW_PALETTE_DOC_URL token in {p} "
                "(build must substitute the installed palette doc URL)")
    return problems


def _check_help_feature_membership(ctx: _WorkspaceContext) -> list[str]:
    """Check 8: a generated help bundle must be included in some feature."""
    problems: list[str] = []
    feature_texts = [ctx.texts.read(p) for p in ctx.files
                     if p.name == "feature.xml"]
    for project in ctx.workspace.iterdir():
        if not project.is_dir() or not project.name.endswith(".help"):
            continue
        if not any(f'id="{project.name}"' in text for text in feature_texts):
            problems.append(
                f"help bundle {project.name} is not included in any design feature "
                "(p2 would not install it with the palette)")
    return problems


_WORKSPACE_CHECKS: tuple[Callable[[_WorkspaceContext], list[str]], ...] = (
    _check_unresolved_content,
    _check_xsd_elements,
    _check_scr_components,
    _check_ecore_references,
    _check_qualifier_again,
    _check_bundle_structure,
    _check_help_doc_url,
    _check_help_feature_membership,
)


def verify_workspace(workspace: Path) -> None:
    """Fail fast on the mistakes that cost us debugging time earlier.

    One directory walk, one read per text file, one parse per XML/ecore file.
    """
    ctx = _WorkspaceContext(
        workspace=workspace,
        files=[p for p in workspace.rglob("*") if p.is_file()],
        texts=_TextCache(),
    )
    problems: list[str] = []
    for check in _WORKSPACE_CHECKS:
        problems.extend(check(ctx))
    if problems:
        raise SystemExit("[palettekit] verification failed:\n - " + "\n - ".join(problems))
    output.info("workspace verification passed")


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
    output.info("palette verification passed")
