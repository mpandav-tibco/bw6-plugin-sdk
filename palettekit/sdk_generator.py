"""Multi-activity (SDK mode) palette generation.

The single-activity template is rendered once per activity, then each copy is
given a unique bundle/package identity and merged into one palette. This keeps
the working single-activity generator intact while supporting N activities.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import replace
from pathlib import Path

from . import fsutil
from .descriptor import Activity, Descriptor
from .generator import render
from .render_model import build_render_model


def _replace_ids(text: str, descriptor: Descriptor, activity: Activity) -> str:
    base = descriptor.palette.package
    pal = descriptor.palette.name.lower()
    act = activity.name.lower()
    mapping = {
        f"{base}.palette.{pal}.design.feature": f"{base}.palette.{pal}.design.feature.{act}",
        f"{base}.palette.{pal}.model.feature": f"{base}.palette.{pal}.model.feature.{act}",
        f"{base}.palette.{pal}.runtime.feature": f"{base}.palette.{pal}.runtime.feature.{act}",
        f"{base}.palette.{pal}.design": f"{base}.palette.{pal}.design.{act}",
        f"{base}.palette.{pal}.model": f"{base}.palette.{pal}.model.{act}",
        f"{base}.palette.{pal}.runtime": f"{base}.palette.{pal}.runtime.{act}",
    }
    ordered = sorted(mapping, key=len, reverse=True)
    pattern = re.compile(
        "(" + "|".join(re.escape(old) for old in ordered) + r")(?:\." + re.escape(act) + ")?"
    )

    def replace(match: re.Match[str]) -> str:
        # Already activity-suffixed identifiers are left untouched.
        if match.group(0) != match.group(1):
            return match.group(0)
        return mapping[match.group(1)]

    return pattern.sub(replace, text)


def _relocate_java(project: Path) -> None:
    for root in ("src", "src-custom"):
        src_root = project / root
        if not src_root.is_dir():
            continue
        for java in list(src_root.rglob("*.java")):
            text = java.read_text(errors="surrogateescape")
            m = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.MULTILINE)
            if not m:
                continue
            target = src_root.joinpath(*m.group(1).split(".")) / java.name
            if java != target:
                target.parent.mkdir(parents=True, exist_ok=True)
                fsutil.move(java, target)
        for directory in sorted((p for p in src_root.rglob("*") if p.is_dir()), reverse=True):
            if not any(directory.iterdir()):
                directory.rmdir()


_SKIP_SUFFIXES = frozenset({".png", ".jar", ".class"})


def _rename_projects(staging: Path, descriptor: Descriptor, activity: Activity) -> None:
    """Rename project directories to their activity-suffixed identities."""
    for project in sorted(p for p in staging.iterdir() if p.is_dir()):
        new_name = _replace_ids(project.name, descriptor, activity)
        if new_name != project.name:
            fsutil.rename(project, staging / new_name)


def _model_projects(staging: Path) -> list[Path]:
    return [p for p in staging.iterdir() if p.is_dir() and ".model." in p.name]


def _rewrite_namespace(path: Path, text: str, ns_old: str, ns_new: str,
                       model_projects: list[Path]) -> str:
    """Make the model namespace unique per activity."""
    if any(path.is_relative_to(project) for project in model_projects):
        return text.replace(ns_old, ns_new)
    if path.name == "plugin.xml":
        return re.sub(r'(ePackageNSURI=")' + re.escape(ns_old) + r'(")',
                      lambda m: m.group(1) + ns_new + m.group(2), text)
    return text


def _rewrite_staging_file(path: Path, descriptor: Descriptor, activity: Activity,
                          ns_old: str, ns_new: str, model_projects: list[Path]) -> None:
    try:
        text = path.read_text(errors="surrogateescape")
    except OSError:
        return
    new = _replace_ids(text, descriptor, activity)
    new = _rewrite_namespace(path, new, ns_old, ns_new, model_projects)
    if new != text:
        path.write_text(new, errors="surrogateescape")


def _rewrite_staging_text(staging: Path, descriptor: Descriptor, activity: Activity,
                          ns_old: str, ns_new: str, model_projects: list[Path]) -> None:
    """Rewrite the text content of every rewritable staging file."""
    for path in staging.rglob("*"):
        if not path.is_file() or path.suffix.lower() in _SKIP_SUFFIXES:
            continue
        _rewrite_staging_file(path, descriptor, activity, ns_old, ns_new, model_projects)


def _relocate_staging_java(staging: Path) -> None:
    """Relocate Java sources to their (new) packages."""
    for project in staging.iterdir():
        if project.is_dir():
            _relocate_java(project)


def _strip_palette_drawer(staging: Path, act: str) -> None:
    """Remove the palette drawer extension from a non-first design bundle."""
    design = next((p for p in staging.iterdir() if p.name.endswith(f".design.{act}")), None)
    if design:
        plugin_xml = design / "plugin.xml"
        if plugin_xml.exists():
            text = plugin_xml.read_text()
            text = re.sub(r"\s*<extension\s+point=\"com\.tibco\.bw\.design\.Palette\">.*?</extension>",
                          "", text, flags=re.DOTALL)
            plugin_xml.write_text(text)


def _postprocess(staging: Path, descriptor: Descriptor, activity: Activity, first: bool) -> None:
    act = activity.name.lower()
    ns_old = descriptor.palette.namespace
    ns_new = f"{ns_old}/{activity.name}"

    # 1. rename project directories
    _rename_projects(staging, descriptor, activity)
    model_projects = _model_projects(staging)

    # 2. rewrite text content
    _rewrite_staging_text(staging, descriptor, activity, ns_old, ns_new, model_projects)

    # 3. relocate Java sources to their (new) packages
    _relocate_staging_java(staging)

    # 4. only the first design bundle owns the palette drawer
    if not first:
        _strip_palette_drawer(staging, act)


def generate(descriptor: Descriptor, out_dir: Path, staging_root: Path) -> Path:
    """Render and merge all activities of a palette."""
    if out_dir.exists():
        fsutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    if staging_root.exists():
        fsutil.rmtree(staging_root)
    staging_root.mkdir(parents=True)

    for i, activity in enumerate(descriptor.activities):
        single = replace(descriptor, activities=[activity])
        rm = build_render_model(single, activity=activity)
        staging = staging_root / f"activity-{i}"
        render(rm, staging)
        _postprocess(staging, descriptor, activity, first=(i == 0))
        for project in sorted(staging.iterdir()):
            if project.is_dir():
                target = out_dir / project.name
                if target.exists():
                    raise SystemExit(f"[palettekit] duplicate generated project {project.name}")
                shutil.copytree(project, target)
    return out_dir
