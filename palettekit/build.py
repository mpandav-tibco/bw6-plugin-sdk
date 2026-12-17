"""Build, package and install a generated BW6 palette."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import fsutil, javac_classpath
from .bwinstall import bw_dir, studio_dir
from .descriptor import Descriptor
from .errors import BuildError
from .generator import render, warn_orphan_logic
from .help_bundle import finalize_help_urls
from .manifest import get as manifest_get
from .manifest import headers as manifest_headers
from .verify import verify_palette, verify_workspace

SKIP_DIRS = {"src", "src-custom", ".settings"}
SKIP_FILES = {".project", ".classpath", "build.properties", ".DS_Store"}


def _read(path: Path) -> str:
    return path.read_text(errors="surrogateescape")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, errors="surrogateescape")


def finalize_versions(workspace: Path, qualifier: str) -> None:
    """Replace Eclipse's .qualifier with a unique build qualifier.

    The qualifier must change on every build: p2 keys artifacts by version, so
    reusing 1.0.0 silently leaves the old bundle installed in Studio.
    """
    for path in workspace.rglob("*"):
        if not path.is_file() or path.suffix.lower() in {".png", ".jar", ".class"}:
            continue
        try:
            text = _read(path)
        except OSError:
            continue
        if ".qualifier" in text:
            _write(path, text.replace(".qualifier", "." + qualifier))


def _find_jre_bin(bw_home: Path, name: str) -> Path:
    # macOS layout
    candidates = [
        bw_home / "tibcojre64" / "17" / "Contents" / "Home" / "bin" / name,
        bw_home / "tibcojre64" / "11" / "Contents" / "Home" / "bin" / name,
        # Linux/Windows layout
        bw_home / "tibcojre64" / "17" / "bin" / name,
        bw_home / "tibcojre64" / "11" / "bin" / name,
        bw_home / "tibcojre64" / "17" / "bin" / f"{name}.exe",
        bw_home / "tibcojre64" / "11" / "bin" / f"{name}.exe",
    ]
    for p in candidates:
        if p.exists():
            return p
    # fallback to the conventional macOS path (preserves previous behavior/error shape)
    return candidates[0]


def _bw_paths(bw_home: Path) -> dict[str, Path]:
    return {
        "bw": bw_dir(bw_home),
        "studio": studio_dir(bw_home),
        "bundlepool": bw_home / "eclipse-platform" / "bundlepool" / "1.0",
        "touchpoint": bw_home
        / "eclipse-platform"
        / "bundlepool"
        / "1.0"
        / "org.eclipse.equinox.p2.touchpoint.eclipse",
        "p2dir": bw_home / "tools" / "p2director" / "eclipse",
        "java": _find_jre_bin(bw_home, "java"),
        "javac": _find_jre_bin(bw_home, "javac"),
    }


def _cache_root() -> Path:
    return Path(os.environ.get("PALETTEKIT_CACHE_DIR", Path.home() / ".cache" / "palettekit"))


# Bump when the ordering/selection logic changes so stale caches are ignored.
_CLASSPATH_SCHEME = 2

_JAR_NAME = re.compile(r"^(?P<name>.+?)_(?P<ver>\d+(?:\.\d+)*)(?:[.\-_].*)?\.jar$")


def _jar_identity(path: Path) -> tuple[str, tuple[int, ...]]:
    """Return ``(bundle name, numeric version)`` parsed from a jar file name."""
    m = _JAR_NAME.match(path.name)
    if not m:
        return path.name, ()
    return m.group("name"), tuple(int(x) for x in m.group("ver").split("."))


def _ordered_jars(root: Path) -> list[Path]:
    """Jars under ``root`` grouped by bundle, highest version first.

    A BW installation keeps several versions of one bundle side by side (base
    plus hotfixes). javac takes the first class it finds, so the newest version
    must come first or patched APIs (e.g. ``SharedResourceContext``) are hidden.
    A plain lexicographic sort gets this wrong (``.005`` < ``.028`` but also
    ``6.9`` > ``6.10``).
    """
    jars = list(root.rglob("*.jar"))
    by_name: dict[str, list[tuple[tuple[int, ...], Path]]] = {}
    for jar in jars:
        name, version = _jar_identity(jar)
        by_name.setdefault(name, []).append((version, jar))
    ordered: list[Path] = []
    for name in sorted(by_name):
        # version descending; the path breaks ties deterministically
        for _, jar in sorted(by_name[name], key=lambda t: (t[0], str(t[1])), reverse=True):
            ordered.append(jar)
    return ordered


_SWT_PLATFORMS = {
    "win32": ("org.eclipse.swt.win32.win32.x86_64_*.jar",),
    "linux": ("org.eclipse.swt.gtk.linux.x86_64_*.jar",),
    "darwin": ("org.eclipse.swt.cocoa.macosx.aarch64_*.jar",
               "org.eclipse.swt.cocoa.macosx.x86_64_*.jar"),
}


def _classpath_stamp(bw_home: Path) -> tuple:
    paths = _bw_paths(bw_home)
    roots = [
        paths["bw"] / "p2repos" / "plugins",
        paths["touchpoint"] / "plugins",
        paths["bw"] / "system" / "shared",
        paths["bw"] / "system" / "hotfix" / "shared",
        bw_home / "p2repos",
    ]
    return (_CLASSPATH_SCHEME,) + tuple(
        (str(r), r.stat().st_mtime_ns if r.exists() else 0) for r in roots)


def _classpath(bw_home: Path) -> list[str]:
    key = hashlib.sha256(repr(_classpath_stamp(bw_home)).encode()).hexdigest()[:16]
    cache = _cache_root() / f"classpath-{key}.json"
    if cache.is_file():
        try:
            return json.loads(cache.read_text())
        except (OSError, ValueError):
            pass

    paths = _bw_paths(bw_home)
    entries: list[str] = []

    def add_jars(root: Path) -> None:
        if root.exists():
            entries.extend(str(p) for p in _ordered_jars(root))

    # hotfix must come before base so patched APIs win (e.g. SharedResourceContext)
    add_jars(paths["bw"] / "system" / "hotfix" / "shared")
    add_jars(paths["bw"] / "system" / "shared")
    add_jars(paths["bw"] / "p2repos" / "plugins")
    add_jars(paths["touchpoint"] / "plugins")

    # SWT platform fragment (API only). Prefer the newest fragment for this
    # host; other platforms' fragments under p2repos are also on the classpath
    # via add_jars above, which is harmless for compilation.
    swt_patterns = _SWT_PLATFORMS.get(
        "win32" if sys.platform.startswith("win") else
        "linux" if sys.platform.startswith("linux") else "darwin", ())
    for pattern in swt_patterns:
        found = sorted((bw_home / "p2repos").rglob(pattern),
                       key=lambda p: (_jar_identity(p)[1], str(p)), reverse=True)
        if found:
            entries.append(str(found[0]))
            break

    # JAXB for the runtime bundle
    for pattern in ("javax.xml.bind_*.jar", "jakarta.xml.bind_*.jar"):
        for jar in (bw_home / "p2repos").rglob(pattern):
            entries.append(str(jar))
            break

    # Exploded OSGi bundles (e.g. genxdm API)
    shared = paths["bw"] / "system" / "shared"
    if shared.exists():
        for d in sorted(shared.iterdir()):
            if d.is_dir() and (d / "META-INF" / "MANIFEST.MF").exists():
                entries.append(str(d))

    # de-duplicate, preserve order
    seen: set[str] = set()
    out = []
    for e in entries:
        if e not in seen:
            seen.add(e)
            out.append(e)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out))
    return out


def _entry_identity(entry: str) -> str:
    """Bundle name of a classpath entry (versions of one bundle share it)."""
    match = _JAR_NAME.match(Path(entry).name)
    return match.group("name") if match else entry


def _package_index(bw_home: Path, entries: list[str]) -> dict[str, list[int]]:
    """Package -> classpath indices, cached per BW install (and classpath scheme)."""
    key = hashlib.sha256(repr((_classpath_stamp(bw_home), len(entries))).encode()).hexdigest()[:16]
    cache = _cache_root() / f"pkgindex-{key}.json"
    if cache.is_file():
        try:
            data = json.loads(cache.read_text())
            if data.get("entries") == len(entries):
                return data["index"]
        except (OSError, ValueError, KeyError):
            pass
    index = javac_classpath.build_index(entries)
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"entries": len(entries), "index": index}))
    except OSError:
        pass
    return index


_EXTENDED = "\\\\?\\"          # \\?\
_EXTENDED_UNC = _EXTENDED + "UNC\\"   # \\?\UNC\


def _strip_extended_prefix(path: str) -> str:
    """Drop the Windows extended-length prefix (backslash-backslash-?-backslash)."""
    if path.startswith(_EXTENDED_UNC):
        return "\\\\" + path[len(_EXTENDED_UNC):]
    if path.startswith(_EXTENDED):
        return path[len(_EXTENDED):]
    return path


def _native_path(path: Path) -> Path:
    """Absolute path in the plain form Eclipse launchers accept for -data and output dirs."""
    return Path(_strip_extended_prefix(str(path.resolve())))


def _codegen_cache_key(project: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted((project / "model").rglob("*")):
        if path.is_file():
            digest.update(str(path.relative_to(project)).encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _emf_cache_root() -> Path:
    return _cache_root() / "emf"


def run_emf_codegen(workspace: Path, bw_home: Path, work: Path, jobs: int = 2) -> None:
    """Regenerate the model Java from ecore/genmodel with Eclipse's own EMF generator.

    Results are cached by the hash of the ecore/genmodel content, and independent
    model projects are generated in parallel.
    """
    paths = _bw_paths(bw_home)
    launcher = _p2_launcher(paths)
    configuration = paths["studio"] / "configuration"
    cache_root = _emf_cache_root()
    cache_root.mkdir(parents=True, exist_ok=True)
    (work / "emf").mkdir(parents=True, exist_ok=True)

    tasks = []
    for project in sorted(workspace.iterdir()):
        if not (project.is_dir() and ".model" in project.name and (project / "model").is_dir()):
            continue
        genmodels = sorted((project / "model").glob("*.genmodel"))
        if not genmodels:
            continue
        key = _codegen_cache_key(project)
        tasks.append((project, genmodels, key, cache_root / key))

    def generate(task) -> None:
        project, genmodels, key, cache = task
        if (cache / "src").is_dir():
            print(f"[palettekit] EMF codegen {project.name} (cached {key})")
            if (project / "src").exists():
                shutil.rmtree(project / "src")
            shutil.copytree(cache / "src", project / "src")
            return

        # One model project holds one genmodel per activity: generate every
        # one and merge the Java trees. The cache key is project-level, so a
        # cached project always contains the output of all its genmodels.
        combined = work / "emf" / project.name
        if combined.exists():
            fsutil.rmtree(combined)
        combined.mkdir(parents=True)
        for genmodel in genmodels:
            label = f"{project.name}-{genmodel.stem}"
            # Create the directories first and only then resolve them: resolving a
            # path that does not exist yet can return a "\\?\C:\..." form on
            # Windows, which Eclipse rejects for -data ("metadata area could not be
            # written"). That made parallel cold-cache builds fail intermittently.
            target = work / "emf" / label
            data = work / "emf" / ("ws-" + label)
            for path in (target, data):
                if path.exists():
                    fsutil.rmtree(path)
                path.mkdir(parents=True)
            target, data = _native_path(target), _native_path(data)
            # A private configuration area on top of Studio's (shared, read-only):
            # parallel launches then share no state, and nothing is written into
            # the Studio installation (it used to collect a log file per build).
            private = work / "emf" / ("cfg-" + label)
            private.mkdir(parents=True, exist_ok=True)
            private = _native_path(private)

            print(f"[palettekit] EMF codegen {project.name} ({genmodel.name}, {key})")
            proc = subprocess.run(
                [
                    str(paths["java"]),
                    f"-Dosgi.sharedConfiguration.area={configuration.resolve().as_uri()}",
                    "-jar", str(launcher),
                    "-configuration", str(private),
                    "-data", str(data),
                    "-application", "org.eclipse.emf.codegen.ecore.Generator",
                    "-model", str(_native_path(genmodel)), str(target),
                ],
                capture_output=True, text=True, check=False,
            )
            generated = target / "src"
            if not generated.is_dir() or not any(generated.rglob("*.java")):
                raise SystemExit(
                    f"[palettekit] EMF codegen produced no Java for {project.name}\n"
                    + "\n".join(proc.stdout.splitlines()[-40:])
                )
            shutil.copytree(generated, combined, dirs_exist_ok=True)
        if cache.exists():
            shutil.rmtree(cache)
        cache.mkdir(parents=True)
        shutil.copytree(combined, cache / "src")
        if (project / "src").exists():
            shutil.rmtree(project / "src")
        shutil.copytree(combined, project / "src")

    if tasks:
        with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            for future in [pool.submit(generate, task) for task in tasks]:
                future.result()


_JAVAC_RETRIES = 8


def _learned_path(bw_home: Path) -> Path:
    stamp = hashlib.sha256(repr(_classpath_stamp(bw_home)).encode()).hexdigest()[:16]
    return _cache_root() / f"learned-classpath-{stamp}.json"


def _load_learned(bw_home: Path) -> dict[str, list[str]]:
    """Packages that earlier compiles needed beyond their imports, per project kind.

    javac names one missing supertype at a time, so the first compile of a
    generated bundle needs several widenings. They are the same for every
    palette (the generated code has the same shape), so they are remembered.
    """
    try:
        data = json.loads(_learned_path(bw_home).read_text())
        return {k: list(v) for k, v in data.items()}
    except (OSError, ValueError):
        return {}


def _save_learned(bw_home: Path, learned: dict[str, list[str]]) -> None:
    try:
        path = _learned_path(bw_home)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({k: sorted(set(v)) for k, v in learned.items()}))
    except OSError:
        pass


def _run_javac(javac: Path, work: Path, project: Path, sources: list[str],
               classpath: list[str]) -> subprocess.CompletedProcess:
    argfile = work / f"javac-{project.name}.args"
    lines = ["-nowarn", "-proc:none", "-source", "8", "-target", "8", "-encoding", "UTF-8",
             "-cp", os.pathsep.join(classpath), "-d", str(project), *sources]
    argfile.write_text("\n".join(lines))
    return subprocess.run([str(javac), f"@{argfile}"], capture_output=True, text=True, check=False)


_JAVAC_FILE = re.compile(r"^(?P<path>.+?\.java)(?=:\d+: )", re.MULTILINE)


def remap_to_logic(output: str, logic_dir: Path | None) -> str:
    """Show javac errors in a user-owned class with the path of the file the author edits.

    The build compiles a copy under ``build/workspace``; pointing at that copy sends the
    author to a file they must not edit, because the next build overwrites it. The copy
    only differs from ``logic/<file>`` in its package line, so line numbers are the same.
    """
    if logic_dir is None or not logic_dir.is_dir():
        return output

    def original(copy: Path) -> Path | None:
        for candidate in sorted(logic_dir.rglob(copy.name)):
            parent = candidate.relative_to(logic_dir).parent.parts
            if not parent or copy.parent.parts[-len(parent):] == parent:
                return candidate
        return None

    def replace(match: re.Match) -> str:
        found = original(Path(match.group("path")))
        return str(found) if found else match.group("path")

    return _JAVAC_FILE.sub(replace, output)


@dataclass
class _CompileContext:
    javac: Path
    work: Path
    base_classpath: list[str]
    selector: javac_classpath.Selector | None
    learned: dict[str, list[str]]
    logic_dir: Path | None = None


def _make_selector(bw_home: Path, base_classpath: list[str]) -> javac_classpath.Selector | None:
    if os.environ.get("PALETTEKIT_FULL_CLASSPATH", "") not in ("", "0"):
        return None
    return javac_classpath.Selector(
        base_classpath, _package_index(bw_home, base_classpath), identity=_entry_identity)


def _compile_narrowed(ctx: _CompileContext, project: Path, sources: list[str], kind: str,
                      upstream: list[str]) -> tuple[subprocess.CompletedProcess | None, list[str]]:
    """Try the narrowed classpath; ``(None, found)`` means use the full classpath."""
    selector = ctx.selector
    if selector is None:
        return None, []
    names = javac_classpath.source_packages(sources) | set(ctx.learned.get(kind, ()))
    chosen = selector.initial(names)
    found: list[str] = []
    proc: subprocess.CompletedProcess | None = None
    for _attempt in range(_JAVAC_RETRIES + 1):
        proc = _run_javac(ctx.javac, ctx.work, project, sources,
                          upstream + selector.classpath(chosen))
        if proc.returncode == 0:
            break
        missing = selector.missing_from_errors(proc.stdout + proc.stderr)
        if not selector.add(chosen, missing):
            break
        found.extend(missing)
    if proc is not None and proc.returncode != 0:
        proc = None  # narrow classpath did not converge: use the full one
    return proc, found


def _compile_one_project(ctx: _CompileContext, project: Path, sources: list[str],
                         kind: str, upstream: list[str]) -> list[str]:
    """Compile one project; returns packages that had to be added to its classpath."""
    print(f"[palettekit] javac {project.name} ({len(sources)} files)")
    found: list[str] = []
    proc: subprocess.CompletedProcess | None = None
    if ctx.selector is not None:
        proc, found = _compile_narrowed(ctx, project, sources, kind, upstream)
    if proc is None:
        proc = _run_javac(ctx.javac, ctx.work, project, sources, upstream + ctx.base_classpath)
    if proc.returncode != 0:
        sys.stdout.write(remap_to_logic(proc.stdout, ctx.logic_dir))
        sys.stderr.write(remap_to_logic(proc.stderr, ctx.logic_dir))
        raise BuildError(f"javac failed for {project.name}; the errors are listed above"
                         + (f" (paths under {ctx.logic_dir} are your own files)" if ctx.logic_dir else ""))
    return found


def _project_sources(project: Path) -> list[str]:
    sources: list[str] = []
    for root in ("src", "src-custom"):
        if (project / root).exists():
            sources.extend(str(p) for p in sorted((project / root).rglob("*.java")))
    return sources


def _work_items(group: list[Path]) -> list[tuple[Path, list[str]]]:
    items: list[tuple[Path, list[str]]] = []
    for project in group:
        sources = _project_sources(project)
        if sources:
            items.append((project, sources))
    return items


def _compile_work_items(ctx: _CompileContext, kind: str,
                        work_items: list[tuple[Path, list[str]]],
                        upstream: list[str], jobs: int) -> list[list[str]]:
    if jobs > 1 and len(work_items) > 1:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            return list(pool.map(
                lambda item, kind=kind, upstream=upstream: _compile_one_project(
                    ctx, item[0], item[1], kind, upstream),
                work_items))
    return [_compile_one_project(ctx, project, sources, kind, upstream)
            for project, sources in work_items]


def _compile_kind_group(ctx: _CompileContext, kind: str, group: list[Path],
                        workspace_classpath: list[str], jobs: int) -> None:
    work_items = _work_items(group)
    upstream = list(workspace_classpath)
    results = _compile_work_items(ctx, kind, work_items, upstream, jobs)
    for found in results:
        ctx.learned.setdefault(kind, []).extend(found)
    workspace_classpath.extend(str(project) for project, _ in work_items)


def _kind_groups(workspace: Path, kind: str) -> list[list[Path]]:
    projects = [p for p in sorted(workspace.iterdir()) if p.is_dir() and f".{kind}" in p.name]
    return [
        [p for p in projects if ".sharedresource." in p.name],
        [p for p in projects if ".sharedresource." not in p.name],
    ]


def compile_projects(workspace: Path, bw_home: Path, work: Path, jobs: int = 1,
                     logic_dir: Path | None = None) -> None:
    """Compile model, design and runtime bundles with the BW jars.

    Each project gets a classpath narrowed to what it imports (see
    ``javac_classpath``): javac's start-up cost grows with the number of
    classpath entries, and the full BW list has thousands. If javac still
    reports something missing after a few widenings, the project is compiled
    with the full classpath, so the result is the same as before, only faster.
    ``PALETTEKIT_FULL_CLASSPATH=1`` skips the narrowing.

    Kinds still compile in order (model, design, runtime), and shared-resource
    projects before the palette projects that reference them. Within one of
    those groups the projects do not depend on each other, so up to ``jobs``
    of them compile at the same time.
    """
    paths = _bw_paths(bw_home)
    base_classpath = _classpath(bw_home)
    selector = _make_selector(bw_home, base_classpath)
    learned = _load_learned(bw_home) if selector is not None else {}
    learned_before = {k: set(v) for k, v in learned.items()}
    workspace_classpath: list[str] = []
    ctx = _CompileContext(javac=paths["javac"], work=work, base_classpath=base_classpath,
                          selector=selector, learned=learned, logic_dir=logic_dir)

    # Model first: the design and runtime bundles depend on it.
    for kind in ("model", "design", "runtime"):
        for group in _kind_groups(workspace, kind):
            _compile_kind_group(ctx, kind, group, workspace_classpath, jobs)
    if selector is not None and {k: set(v) for k, v in learned.items()} != learned_before:
        _save_learned(bw_home, learned)


def _bundle_version(project: Path, version: str) -> str:
    manifest = project / "META-INF" / "MANIFEST.MF"
    if manifest.exists():
        found = manifest_get(manifest_headers(manifest), "Bundle-Version")
        if found:
            return found
    return version


def _jar_entries(project: Path) -> list[tuple[Path, str]]:
    """Files to package, as ``(source, archive name)`` pairs.

    Compiled classes sit at the project root and are packaged as-is.  Source
    roots (``src``/``src-custom``) contribute only their non-Java resources
    (for example ``messages.properties`` next to ``Messages.java``), stored
    at the package path the source root stands for; ``.java`` sources are
    never packaged.  First entry wins on duplicate archive names.
    """
    entries: dict[str, Path] = {}
    for path in sorted(project.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(project)
        if path.name in SKIP_FILES or rel.parts[:2] == ("META-INF", "MANIFEST.MF"):
            continue
        if rel.parts[0] in SKIP_DIRS:
            if rel.parts[0] == ".settings" or path.suffix.lower() == ".java":
                continue
            arcname = "/".join(rel.parts[1:])
        else:
            arcname = str(rel)
        entries.setdefault(arcname, path)
    return [(path, arcname) for arcname, path in sorted(entries.items())]


def jar_plugins(workspace: Path, dist: Path, version: str) -> None:
    for project in sorted(workspace.iterdir()):
        if not project.is_dir() or ".feature" in project.name:
            continue
        if not (project / "META-INF" / "MANIFEST.MF").exists():
            continue
        ver = _bundle_version(project, version)
        name = project.name
        kind = "runtime" if (".runtime." in name or name.endswith(".runtime")) else "design"
        target_dirs = [dist / kind / "plugins"]
        if ".model." in name or name.endswith(".model"):
            # The model bundle is needed at design time and at runtime.
            target_dirs.append(dist / "runtime" / "plugins")
        manifest = project / "META-INF" / "MANIFEST.MF"
        for target_dir in target_dirs:
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / f"{name}_{ver}.jar"
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.write(manifest, "META-INF/MANIFEST.MF")
                for path, arcname in _jar_entries(project):
                    zf.write(path, arcname)
            print(f"[palettekit] jar {target.name}")


def copy_features(workspace: Path, dist: Path, version: str) -> None:
    for project in sorted(workspace.iterdir()):
        if not project.is_dir() or ".feature" not in project.name:
            continue
        # Model features carry the model and runtime bundles and ship with the
        # runtime palette; design features (palette and shared resources) are
        # the ones published into the Studio p2 repository.
        if ".model.feature" in project.name:
            target_dirs = [dist / "runtime" / "features" / project.name]
        else:
            target_dirs = [dist / "design" / "features" / project.name]
        for target in target_dirs:
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(project, target)
            for junk in (".project", "build.properties", ".settings"):
                p = target / junk
                if p.is_dir():
                    shutil.rmtree(p)
                elif p.exists():
                    p.unlink()
        print(f"[palettekit] feature {project.name}")


def _run_p2(cmd: list[str], label: str) -> None:
    """Run a p2 application and print only the meaningful progress lines."""
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    output = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        log = Path(os.environ.get("PALETTEKIT_LOG_DIR", tempfile.gettempdir())) / f"palettekit-p2-{label}.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(output)
            print(f"[palettekit] p2 {label} failed (full log: {log})")
        except OSError:
            print(f"[palettekit] p2 {label} failed")
        print(output[-4000:] if len(output) > 4000 else output)
        raise subprocess.CalledProcessError(proc.returncode, cmd)
    for line in output.splitlines():
        if line.startswith(
            (
                "Installing ",
                "Uninstalling ",
                "Operation completed",
                "Generating metadata",
                "Generation completed",
            )
        ):
            print("  " + line)
    if "There were errors" in output:
        log = Path(os.environ.get("PALETTEKIT_LOG_DIR", tempfile.gettempdir())) / f"palettekit-p2-{label}.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(output)
            print(f"  (p2 reported errors/warnings; operation completed - see {log})")
        except OSError:
            print("  (p2 reported unrelated OSGi startup warnings; the operation completed)")


def publish_p2(dist: Path, bw_home: Path) -> Path:
    paths = _bw_paths(bw_home)
    launcher = _p2_launcher(paths)
    source = (dist / "design").resolve()
    repo = (dist / "p2repos").resolve()
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir(parents=True)
    cmd = [
        str(paths["java"]),
        "-jar",
        str(launcher),
        "-application",
        "org.eclipse.equinox.p2.publisher.FeaturesAndBundlesPublisher",
        "-source",
        str(source),
        "-metadataRepository",
        Path(repo).resolve().as_uri(),
        "-artifactRepository",
        Path(repo).resolve().as_uri(),
        "-publishArtifacts",
        "-append",
    ]
    print("[palettekit] publishing p2 repository")
    _run_p2(cmd, "publish")
    return repo


def _demo_readme(descriptor: Descriptor) -> str:
    p = descriptor.palette
    a = descriptor.activity
    return f"""# {p.display_name} {p.version}

Generated by **palettekit**, a descriptor-driven SDK for BusinessWorks 6
extensions.

This palette contains one synchronous activity:

- **{a.name}** - {a.description}

## What is in this zip

| Folder | Purpose |
|---|---|
| `palette/design/` | Design-time bundles and features (installed into Studio) |
| `palette/runtime/` | Runtime bundles used by the BW engine |
| `palette/p2repos/` | p2 repository used to install the design features |
| `demo/studio-projects/` | Optional: import these Eclipse projects instead of installing |
| `demo/bw-app/` | Sample BW application using the activity |

## Install into Business Studio

The palette is already installed with:

```bash
palettekit install -d palette.yaml --bw-home <BW_HOME>
```

If you are installing from this zip instead:

1. Copy `palette/{p.version}/` to `<BW_HOME>/bw/palettes/{p.name.lower()}/{p.version}/`.
2. Create `<BW_HOME>/bw/<version>/ext/palettes/{p.package}.{p.name.lower()}.link`:

```
name={p.display_name}
type=bw6
layout=bw6ext
location=file:<BW_HOME>/bw/palettes/{p.name.lower()}/{p.version}/
```

3. Install the design features with the p2 director (or use
   `palettekit install`), then restart Business Studio.

## Test in Studio

1. Restart Business Studio.
2. Import the projects from `demo/bw-app/`:
   - `PriceOrderDemo.application`
   - `PriceOrderDemo`
3. Open `PriceOrderDemo/Processes/priceorderdemo/MainProcess.bwp`.
4. The activity appears under the **{p.display_name}** palette drawer.
5. Run or debug the process. The Timer starter fires once, the activity
   prices the sample order (3 line items, GOLD customer, SAVE10 discount,
   express shipping, {a.property.label}) and writes the structured result to
   the `PriceOrder` output variable.

The same flow was verified headlessly with the BW design-time console:

```bash
bwdesign
> system:import <zip>/demo/bw-app
> system:validate PriceOrderDemo
> system:export -e PriceOrderDemo.application <out>
```

## Useful CLI commands

```bash
palettekit generate -d palette.yaml -o build      # render Eclipse projects
palettekit build    -d palette.yaml -o build --bw-home <BW_HOME>
palettekit install  -d palette.yaml -o build --bw-home <BW_HOME>
palettekit install  -d palette.yaml -o build --bw-home <BW_HOME> --no-studio
palettekit clean
```
"""


def write_palette_docs(descriptor: Descriptor, palette_dir: Path) -> list[Path]:
    """Write the HTML user guide into ``<palette_dir>/doc`` of the distribution.

    The distribution copy of index.html (only) gets the BW Help view
    `#cshid=` redirect script so the context-sensitive help registered
    by the help bundle lands on the activity page; the standalone
    `palettekit docs` output is unchanged.
    """
    from .docgen import generate_docs
    from .help_bundle import inject_cshid_redirect
    written = generate_docs(descriptor, palette_dir / "doc")
    index = palette_dir / "doc" / "index.html"
    if index.is_file():
        text = index.read_text(encoding="utf-8")
        index.write_text(inject_cshid_redirect(text, descriptor),
                         encoding="utf-8", newline="\n")
    print(f"[palettekit] wrote {len(written)} documentation file(s) to {palette_dir / 'doc'}")
    return written


def assemble(dist: Path, workspace: Path, version: str, descriptor: Descriptor,
             include_docs: bool = True) -> Path:
    palette = dist / "palette" / version
    if palette.exists():
        shutil.rmtree(palette)
    palette.mkdir(parents=True)
    for part in ("design", "runtime", "p2repos"):
        shutil.copytree(dist / part, palette / part)
    lib = palette / "lib"
    lib.mkdir()
    # Studio's runtime target references hotfix/runtime/plugins unconditionally.
    (palette / "hotfix" / "runtime" / "plugins").mkdir(parents=True)
    today = __import__("datetime").date.today().isoformat()
    (lib / "bwextension.ini").write_text(
        f"product.name={descriptor.palette.display_name}\n"
        f"product.version={version}\n"
        "product.build=V1\n"
        f"product.vendor={descriptor.palette.provider}\n"
        f"product.build.date={today}\n"
        "product.layout=bw\n"
    )
    (palette / "palette.yaml").write_text(
        descriptor.source.read_text() if descriptor.source else ""
    )
    (palette / "README.md").write_text(_demo_readme(descriptor))
    if include_docs:
        write_palette_docs(descriptor, palette)

    demo = dist / "demo"
    if demo.exists():
        shutil.rmtree(demo)
    demo.mkdir()
    shutil.copytree(workspace, demo / "studio-projects")
    if descriptor.demo_app_dir and descriptor.demo_app_dir.exists():
        shutil.copytree(descriptor.demo_app_dir, demo / "bw-app")
    (demo / "README.md").write_text(_demo_readme(descriptor))

    # Zip root: palette/ + demo/ + README.md
    staging = dist / "package"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir()
    shutil.copytree(palette, staging / "palette")
    shutil.copytree(demo, staging / "demo")
    (staging / "README.md").write_text(_demo_readme(descriptor))
    archive = dist / f"{descriptor.palette.name}-{version}"
    shutil.make_archive(str(archive), "zip", root_dir=staging)
    print(f"[palettekit] demo archive {archive}.zip")
    return palette


def _require_path(path: Path, label: str) -> Path:
    if not path.exists():
        raise SystemExit(f"[palettekit] missing {label}: {path}")
    return path


def _p2_launcher(paths: dict[str, Path]) -> Path:
    plugins = paths["p2dir"] / "plugins"
    if not plugins.is_dir():
        raise SystemExit(f"[palettekit] missing p2 director plugins directory: {plugins}")
    launchers = sorted(plugins.glob("org.eclipse.equinox.launcher_*.jar"))
    if not launchers:
        raise SystemExit(f"[palettekit] missing p2 director launcher under: {plugins}")
    return launchers[-1]


def _preflight_build(bw_home: Path) -> dict[str, Path]:
    paths = _bw_paths(bw_home)
    _require_path(paths["bw"], "BusinessWorks installation")
    _require_path(paths["java"], "bundled JRE java")
    _require_path(paths["javac"], "bundled JRE javac")
    _p2_launcher(paths)
    return paths


def build(descriptor: Descriptor, bw_home: Path, out: Path, emf_codegen: bool = True,
          jobs: int | None = None, include_docs: bool = True) -> Path:
    if jobs is None:
        jobs = min(4, os.cpu_count() or 2)
    version = descriptor.palette.version
    workspace = out / "workspace"
    dist = out / "dist"
    work = out / ".work"
    _preflight_build(bw_home)
    if dist.exists():
        shutil.rmtree(dist)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    dist.mkdir(parents=True)

    print(f"[palettekit] rendering {descriptor.palette.display_name} {version}")
    if len(descriptor.activities) > 1:
        from .sdk_generator import generate as generate_sdk
        generate_sdk(descriptor, workspace, work / "staging")
    else:
        render(descriptor, workspace)
    if descriptor.shared_resources:
        from .sharedresource_generator import generate_shared_resources
        generated = generate_shared_resources(descriptor, workspace)
        print(f"[palettekit] generated {len(descriptor.shared_resources)} shared resource(s) ({len(generated)} projects)")
    from .help_bundle import generate_help_bundle
    help_project = generate_help_bundle(descriptor, workspace)
    print(f"[palettekit] generated Studio help bundle {help_project.name}")
    warn_orphan_logic(descriptor)
    qualifier = __import__("datetime").datetime.now().strftime("%Y%m%d%H%M")
    finalize_versions(workspace, qualifier)
    finalize_help_urls(workspace, bw_home, descriptor)
    verify_workspace(workspace)
    if emf_codegen:
        run_emf_codegen(workspace, bw_home, work, jobs=jobs)

    compile_projects(workspace, bw_home, work, jobs=jobs,
                     logic_dir=Path(descriptor.source).resolve().parent / "logic" if descriptor.source else None)
    jar_plugins(workspace, dist, version)
    copy_features(workspace, dist, version)
    publish_p2(dist, bw_home)
    palette = assemble(dist, workspace, version, descriptor, include_docs=include_docs)
    verify_palette(palette)
    manifest = {
        "name": descriptor.palette.name,
        "displayName": descriptor.palette.display_name,
        "version": version,
        "qualifier": qualifier,
        "activities": [a.name for a in descriptor.activities],
        "projects": sorted(p.name for p in workspace.iterdir() if p.is_dir()),
        "palette": str(palette),
    }
    (dist / "build-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"[palettekit] palette assembled at {palette}")
    return palette



# ---- install/uninstall (moved to install.py; wrappers keep API stable) ----

def _installed_iu_ids(*args, **kwargs):
    from .install import _installed_iu_ids as _f
    return _f(*args, **kwargs)


def _p2_ius(*args, **kwargs):
    from .install import _p2_ius as _f
    return _f(*args, **kwargs)


def _p2_uninstall(*args, **kwargs):
    from .install import _p2_uninstall as _f
    return _f(*args, **kwargs)


def uninstall(*args, **kwargs):
    from .install import uninstall as _f
    return _f(*args, **kwargs)


def _refresh_studio_launch(*args, **kwargs):
    from .install import _refresh_studio_launch as _f
    return _f(*args, **kwargs)


def install(*args, **kwargs):
    from .install import install as _f
    return _f(*args, **kwargs)


def repair(*args, **kwargs):
    from .install import repair as _f
    return _f(*args, **kwargs)
