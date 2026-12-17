"""Palette generation for descriptors with any number of activities.

The single-activity template is rendered once per activity, then the copies
are merged into ONE design bundle, ONE model bundle and ONE runtime bundle,
with two features (design, model).  BW resolves a palette by ONE capability
name and loads only its own model/runtime bundle (per-activity bundles made
all but one activity fail with "Package with uri .../<Activity> not found"),
and the design bundle is one plugin registering every activity.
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
    # The design bundle and feature are palette-level: their Java packages are
    # already per activity (the template path carries the activity name), so
    # only the model and runtime projects get an activity identity here. They
    # are merged back into one bundle each afterwards.
    mapping = {
        f"{base}.palette.{pal}.model.feature": f"{base}.palette.{pal}.model.feature.{act}",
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


_PACKAGE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)


def _relocate_source_root(src_root: Path) -> None:
    """Move sources to their (new) package directories.

    Java files follow their own ``package`` line; non-Java resources follow
    the package of the Java files in the same directory, so
    ``messages.properties`` sits beside the ``Messages.class`` that loads it.
    """
    packages: dict[Path, str] = {}
    for java in src_root.rglob("*.java"):
        match = _PACKAGE.search(java.read_text(errors="surrogateescape"))
        if match:
            packages[java] = match.group(1)
    moves: list[tuple[Path, Path]] = []
    for path in list(src_root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix == ".java":
            pkg = packages.get(path)
        else:
            siblings = {pkg for java, pkg in packages.items() if java.parent == path.parent}
            pkg = siblings.pop() if len(siblings) == 1 else None
        if not pkg:
            continue
        target = src_root.joinpath(*pkg.split(".")) / path.name
        if path != target:
            moves.append((path, target))
    for source, target in moves:
        target.parent.mkdir(parents=True, exist_ok=True)
        fsutil.move(source, target)
    for directory in sorted((p for p in src_root.rglob("*") if p.is_dir()), reverse=True):
        if not any(directory.iterdir()):
            directory.rmdir()


def _relocate_java(project: Path) -> None:
    for root in ("src", "src-custom"):
        src_root = project / root
        if src_root.is_dir():
            _relocate_source_root(src_root)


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
    """Relocate Java sources (and their sibling resources) to their packages."""
    for project in staging.iterdir():
        if project.is_dir():
            _relocate_java(project)


def _strip_palette_drawer(staging: Path, descriptor: Descriptor) -> None:
    """Remove the palette drawer extension from a non-first design render."""
    design = staging / f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.design"
    plugin_xml = design / "plugin.xml"
    if plugin_xml.exists():
        text = plugin_xml.read_text()
        text = re.sub(r"\s*<extension\s+point=\"com\.tibco\.bw\.design\.Palette\">.*?</extension>",
                      "", text, flags=re.DOTALL)
        plugin_xml.write_text(text)


def _postprocess(staging: Path, descriptor: Descriptor, activity: Activity, first: bool) -> None:
    ns_old = descriptor.palette.namespace
    ns_new = f"{ns_old}/{activity.name}"

    # 1. rename project directories
    _rename_projects(staging, descriptor, activity)
    model_projects = _model_projects(staging)

    # 2. rewrite text content
    _rewrite_staging_text(staging, descriptor, activity, ns_old, ns_new, model_projects)

    # 3. relocate Java sources to their (new) packages
    _relocate_staging_java(staging)

    # 4. only the first design render owns the palette drawer
    if not first:
        _strip_palette_drawer(staging, descriptor)


# ---- merge the per-activity renders into one model/runtime bundle per palette ----

def _merge_tree(src: Path, dst: Path) -> None:
    """Copy every entry of ``src`` into ``dst``; an existing path wins."""
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        target = dst / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def _set_symbolic_name(manifest_path: Path, symbolic_name: str) -> None:
    """Force the bundle identity of the merged MANIFEST."""
    from . import manifest as mf

    headers = mf.headers(manifest_path)
    for header in headers:
        if header[0].lower() == "bundle-symbolicname":
            header[1] = symbolic_name
    mf.write(manifest_path, headers)


def _merge_manifest(first: Path, other: Path, target: Path, symbolic_name: str) -> None:
    """Union package headers, keep ONE capability and ONE identity."""
    from . import manifest as mf

    merged = mf.headers(first)
    for name, value in mf.headers(other):
        low = name.lower()
        if low == "bundle-symbolicname":
            continue
        if low in ("export-package", "import-package", "service-component"):
            for entry in mf.entries(value):
                mf.merge(merged, name, entry)
        elif any(header[0].lower() == low for header in merged):
            continue  # first wins: Provide-Capability, Bundle-Version, ...
        else:
            merged.append([name, value])
    for header in merged:
        if header[0].lower() == "bundle-symbolicname":
            header[1] = symbolic_name
    mf.write(target, merged)


def _suffix_model_files(project: Path, act: str) -> None:
    """Give each activity's ecore/genmodel a unique file name."""
    model_dir = project / "model"
    if not model_dir.is_dir():
        return
    for path in sorted(list(model_dir.glob("*.ecore")) + list(model_dir.glob("*.genmodel"))):
        old, new = path.name, f"{path.stem}.{act}{path.suffix}"
        if old == new:
            continue
        fsutil.rename(path, path.with_name(new))
        for text_path in project.rglob("*"):
            if not text_path.is_file() or text_path.suffix.lower() in _SKIP_SUFFIXES:
                continue
            try:
                text = text_path.read_text(errors="surrogateescape")
            except OSError:
                continue
            if old in text:
                text_path.write_text(text.replace(old, new), errors="surrogateescape")


def _point_genmodel_at_project(project: Path, bundle: str) -> None:
    """The merged bundle owns the genmodels (modelDirectory/pluginID)."""
    for genmodel in (project / "model").glob("*.genmodel"):
        text = genmodel.read_text(errors="surrogateescape")
        text = re.sub(r'(modelDirectory="/)[^"/]+(/src")',
                      lambda m: m.group(1) + bundle + m.group(2), text)
        text = re.sub(r'(modelPluginID=")[^"]+(")',
                      lambda m: m.group(1) + bundle + m.group(2), text)
        genmodel.write_text(text, errors="surrogateescape")


_EXTENSION_BLOCK = re.compile(r"[ \t]*<extension\b.*?</extension>\s*", re.DOTALL)


def _merge_plugin_xml(target: Path, other: Path) -> None:
    """Append the other bundle's extensions to the target plugin.xml."""
    text = target.read_text(errors="surrogateescape")
    blocks = _EXTENSION_BLOCK.findall(other.read_text(errors="surrogateescape"))
    if not blocks or "</plugin>" not in text:
        return
    target.write_text(text.replace("</plugin>", "".join(blocks) + "</plugin>", 1),
                      errors="surrogateescape")


def _merge_properties(target: Path, other: Path) -> None:
    """Union two .properties files; the target's value wins on a shared key."""
    text = target.read_text(errors="surrogateescape")
    seen = {line.split("=", 1)[0].strip() for line in text.splitlines()
            if "=" in line and not line.lstrip().startswith(("#", "!"))}
    extra = []
    for line in other.read_text(errors="surrogateescape").splitlines():
        if "=" not in line or line.lstrip().startswith(("#", "!")):
            continue
        key = line.split("=", 1)[0].strip()
        if key in seen:
            continue
        seen.add(key)
        extra.append(line)
    if extra:
        target.write_text(text.rstrip("\n") + "\n" + "\n".join(extra) + "\n",
                          errors="surrogateescape")


def _merge_design_bundle(src: Path, dst: Path) -> None:
    """Merge one activity's design render into the palette design bundle."""
    _merge_manifest(dst / "META-INF" / "MANIFEST.MF",
                    src / "META-INF" / "MANIFEST.MF",
                    dst / "META-INF" / "MANIFEST.MF",
                    f"{dst.name};singleton:=true")
    _merge_plugin_xml(dst / "plugin.xml", src / "plugin.xml")
    _merge_properties(dst / "plugin.properties", src / "plugin.properties")
    _merge_tree(src, dst)


def _merge_model_projects(out_dir: Path, descriptor: Descriptor, acts: list[str]) -> None:
    """Per-activity model bundles -> one model bundle, one capability."""
    base = descriptor.palette.package
    pal = descriptor.palette.name.lower()
    merged = out_dir / f"{base}.palette.{pal}.model"
    projects = [out_dir / f"{merged.name}.{act}" for act in acts]
    fsutil.rename(projects[0], merged)
    _suffix_model_files(merged, acts[0])
    _point_genmodel_at_project(merged, merged.name)
    _set_symbolic_name(merged / "META-INF" / "MANIFEST.MF",
                       f"{merged.name};singleton:=true")
    for project, act in zip(projects[1:], acts[1:], strict=True):
        _suffix_model_files(project, act)
        _point_genmodel_at_project(project, merged.name)
        _merge_plugin_xml(merged / "plugin.xml", project / "plugin.xml")
        _merge_manifest(merged / "META-INF" / "MANIFEST.MF",
                        project / "META-INF" / "MANIFEST.MF",
                        merged / "META-INF" / "MANIFEST.MF",
                        f"{merged.name};singleton:=true")
        _merge_tree(project, merged)
        fsutil.rmtree(project)


def _merge_runtime_projects(out_dir: Path, descriptor: Descriptor, acts: list[str]) -> None:
    """Per-activity runtime bundles -> one runtime bundle, one capability."""
    base = descriptor.palette.package
    pal = descriptor.palette.name.lower()
    merged = out_dir / f"{base}.palette.{pal}.runtime"
    projects = [out_dir / f"{merged.name}.{act}" for act in acts]
    fsutil.rename(projects[0], merged)
    _set_symbolic_name(merged / "META-INF" / "MANIFEST.MF", merged.name)
    for project in projects[1:]:
        _merge_manifest(merged / "META-INF" / "MANIFEST.MF",
                        project / "META-INF" / "MANIFEST.MF",
                        merged / "META-INF" / "MANIFEST.MF", merged.name)
        _merge_tree(project, merged)
        fsutil.rmtree(project)


def _rewrite_file_ids(path: Path, mapping: dict[str, str]) -> None:
    """Apply the longest-first id replacements to one file."""
    if not path.is_file():
        return
    text = path.read_text(errors="surrogateescape")
    for old in sorted(mapping, key=len, reverse=True):
        text = text.replace(old, mapping[old])
    path.write_text(text, errors="surrogateescape")


def _merge_feature_projects(out_dir: Path, descriptor: Descriptor, acts: list[str]) -> None:
    """Collapse the per-activity feature copies into the two palette features.

    The design feature is already palette-level (one render is kept); the
    model feature is one project holding the model and runtime bundles.
    """
    base = descriptor.palette.package
    pal = descriptor.palette.name.lower()
    model_feature = out_dir / f"{base}.palette.{pal}.model.feature"
    fsutil.rename(out_dir / f"{model_feature.name}.{acts[0]}", model_feature)
    for act in acts[1:]:
        fsutil.rmtree(out_dir / f"{model_feature.name}.{act}")
    model_ids = {
        f"{model_feature.name}.{acts[0]}": model_feature.name,
    }
    _rewrite_file_ids(model_feature / "feature.xml", model_ids)
    _rewrite_file_ids(model_feature / ".project", model_ids)


def _rewire_require_bundle(manifest_path: Path, mapping: dict[str, str]) -> None:
    """Point Require-Bundle entries at the merged bundles."""
    from . import manifest as mf

    headers = mf.headers(manifest_path)
    changed = False
    for header in headers:
        if header[0].lower() != "require-bundle":
            continue
        entries = []
        for entry in mf.entries(header[1]):
            name = entry.split(";", 1)[0].strip()
            target = mapping.get(name)
            if target is not None:
                entry = target + entry[len(name):]
                changed = True
            entries.append(entry)
        header[1] = ",".join(entries)
    if changed:
        mf.write(manifest_path, headers)


def _rewire_text_ids(path: Path, mapping: dict[str, str]) -> bool:
    """Replace whole bundle ids (never Java package prefixes) in a text file."""
    text = path.read_text(errors="surrogateescape")
    new = text
    for old in sorted(mapping, key=len, reverse=True):
        new = re.sub(r"(?<![\w.])" + re.escape(old) + r"(?![\w.])", mapping[old], new)
    if new == text:
        return False
    path.write_text(new, errors="surrogateescape")
    return True


def _rewire_merged_references(out_dir: Path, descriptor: Descriptor,
                              acts: list[str]) -> None:
    """Every bundle-level reference to a per-activity bundle -> merged bundle.

    Java package names (``...model.getorder.schemaimport``,
    ``...runtime.getorder``) are NOT bundle references and stay as they are:
    the merged model/runtime bundles export those packages.
    """
    base = descriptor.palette.package
    pal = descriptor.palette.name.lower()
    model = f"{base}.palette.{pal}.model"
    runtime = f"{base}.palette.{pal}.runtime"
    mapping: dict[str, str] = {}
    for act in acts:
        mapping[f"{model}.{act}"] = model
        mapping[f"{runtime}.{act}"] = runtime
        mapping[f"{model}.feature.{act}"] = f"{model}.feature"
    for project in sorted(p for p in out_dir.iterdir() if p.is_dir()):
        _rewire_require_bundle(project / "META-INF" / "MANIFEST.MF", mapping)
        for name in ("plugin.xml", "feature.xml", "build.properties",
                     ".project", ".classpath", "fragment.xml"):
            path = project / name
            if path.is_file():
                _rewire_text_ids(path, mapping)


def _merge_palette_projects(out_dir: Path, descriptor: Descriptor) -> None:
    """Merge the per-activity renders into one design, model and runtime bundle."""
    acts = [activity.name.lower() for activity in descriptor.activities]
    _merge_model_projects(out_dir, descriptor, acts)
    _merge_runtime_projects(out_dir, descriptor, acts)
    _merge_feature_projects(out_dir, descriptor, acts)
    _rewire_merged_references(out_dir, descriptor, acts)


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
            if not project.is_dir():
                continue
            target = out_dir / project.name
            if not target.exists():
                shutil.copytree(project, target)
            elif project.name.endswith(".design"):
                _merge_design_bundle(project, target)
            elif project.name.endswith(".design.feature"):
                continue  # one design feature: the first render's copy is complete
            else:
                raise SystemExit(f"[palettekit] duplicate generated project {project.name}")
    _merge_palette_projects(out_dir, descriptor)
    # The per-activity renders are intermediate: the merged projects above are
    # the output. Dropping them keeps the build tree free of stale bundle names.
    if staging_root.exists():
        fsutil.rmtree(staging_root)
    return out_dir
