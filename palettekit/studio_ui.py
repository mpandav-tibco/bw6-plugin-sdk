"""Provision an isolated Business Studio copy and run SWTBot UI tests in it.

The real BusinessWorks installation is never modified: the copy, the SWTBot
installation, the test bundle and all download/log output live in a cache
directory outside the repository (``~/.palettekit/studio-ui`` by default, or
``PALETTEKIT_STUDIO_UI_HOME``). One Studio session is launched per run against
a fresh workspace; the JUnit XML written by the SWTBot headless application is
the pass/fail signal.

The module itself is generic (no connector or kit names); the kit-specific
orchestration lives under ``tools/qa-studio-ui-windows/``.
"""

from __future__ import annotations

import contextlib
import csv
import gzip
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import fsutil
from . import manifest as manifestmod

SWTBOT_VERSION = "4.2.1"
SWTBOT_UPDATE_SITE = f"https://download.eclipse.org/technology/swtbot/releases/{SWTBOT_VERSION}/"
SWTBOT_IUS = "org.eclipse.swtbot.eclipse.feature.group,org.eclipse.swtbot.eclipse.junit.headless"
STUDIO_PRODUCT_NAME = "TIBCO Business Studio for BusinessWorks"
STUDIO_PROCESS_NAMES = ("TIBCOBusinessStudio", "bwappnode", "bwadmin", "bwdesign")
CACHE_MARKER = "studio-ui-cache.json"
RUN_INFO = "run-info.json"
_VERSION_DIR_RE = re.compile(r"^(\d+)\.(\d+)")

_CONFIG_CACHE_DIRS = (
    ".settings",
    "org.eclipse.osgi",
    "org.eclipse.core.runtime",
    "org.eclipse.equinox.app",
    "org.eclipse.ui.intro.universal",
    "org.eclipse.update",
    "org.eclipse.e4.ui.css.swt.theme",
)


def studio_ui_home() -> Path:
    """Cache root for the Studio copy, SWTBot and test-bundle build output."""
    override = os.environ.get("PALETTEKIT_STUDIO_UI_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".palettekit" / "studio-ui"


def bw_version(bw_home: Path) -> str:
    """The BW major.minor version of an installation, e.g. ``6.12``.

    Read from the TIBCO ``_installInfo/BW_<version>_prodInfo.xml`` files and
    falling back to a version-shaped directory name (``C:/tibco/bw6/6.12``).
    """
    bw_home = Path(bw_home).expanduser().resolve()
    versions: list[tuple[int, ...]] = []
    install_info = bw_home / "_installInfo"
    if install_info.is_dir():
        for info in install_info.glob("BW_*_prodInfo.xml"):
            match = re.match(r"BW_(\d+(?:\.\d+)*)_prodInfo\.xml$", info.name)
            if match:
                versions.append(tuple(int(part) for part in match.group(1).split(".")))
    if versions:
        return ".".join(str(part) for part in max(versions)[:2])
    match = _VERSION_DIR_RE.match(bw_home.name)
    return match.group(0) if match else "unknown"


def studio_copy_root(bw_home: Path, home: Path | None = None) -> Path:
    """Version-keyed cache location of the Studio copy for one BW install."""
    home = home or studio_ui_home()
    return home / bw_version(bw_home) / "studio-copy"


def run_info(bw_home: Path) -> dict[str, str]:
    """Metadata recorded next to the JUnit XML for every Studio UI run."""
    bw_home = Path(bw_home).expanduser().resolve()
    return {
        "bw_home": str(bw_home),
        "bw_version": bw_version(bw_home),
        "studio_title": STUDIO_PRODUCT_NAME,
        "swtbot_version": SWTBOT_VERSION,
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def write_run_info(output_dir: Path, bw_home: Path) -> Path:
    """Write ``run-info.json`` into the run output directory."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / RUN_INFO
    path.write_text(json.dumps(run_info(bw_home), indent=2) + "\n", encoding="utf-8")
    return path


@dataclass
class CopyProvisionResult:
    copy_root: Path
    copied: bool
    rewritten: int = 0


def _studio_eclipses(copy_root: Path) -> list[Path]:
    return sorted(p for p in copy_root.glob("studio/*/eclipse") if p.is_dir())


def _studio_launcher(copy_root: Path) -> Path:
    for eclipse in _studio_eclipses(copy_root):
        for name in ("TIBCOBusinessStudio.exe", "TIBCOBusinessStudio", "TIBCOBusinessStudio.ini"):
            candidate = eclipse / name
            if candidate.is_file():
                return candidate
    raise RuntimeError(f"no TIBCO Business Studio launcher found under {copy_root}")


def _profile_registry(copy_root: Path) -> Path:
    return (copy_root / "eclipse-platform" / "bundlepool" / "1.0"
            / "org.eclipse.equinox.p2.engine" / "profileRegistry")


def _profile_signature(copy_root: Path) -> list[list[int]]:
    registry = _profile_registry(copy_root)
    if not registry.is_dir():
        return []
    entries: list[list[int]] = []
    for path in registry.glob("*.profile/*.profile.gz"):
        stat = path.stat()
        entries.append([stat.st_mtime_ns, stat.st_size])
    entries.sort()
    return entries[-3:]


def source_stamp(bw_home: Path) -> dict[str, Any]:
    """A cheap fingerprint of the source install used to validate the copy."""
    bw_home = bw_home.resolve()
    files: dict[str, list[int]] = {}
    launcher = _studio_launcher(bw_home)
    config = launcher.parent / "configuration" / "config.ini"
    for label, path in (("launcher", launcher), ("config", config)):
        if path.is_file():
            stat = path.stat()
            files[label] = [stat.st_mtime_ns, stat.st_size]
    return {"source": str(bw_home), "files": files,
            "profile": _profile_signature(bw_home)}


def _marker_path(copy_root: Path) -> Path:
    return copy_root.parent / CACHE_MARKER


def is_copy_up_to_date(copy_root: Path, bw_home: Path) -> bool:
    marker = _marker_path(copy_root)
    if not marker.is_file():
        return False
    try:
        recorded = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if recorded != source_stamp(bw_home):
        return False
    try:
        launcher = _studio_launcher(copy_root)
    except RuntimeError:
        return False
    bundles = launcher.parent / "configuration" / "org.eclipse.equinox.simpleconfigurator" / "bundles.info"
    if not bundles.is_file():
        return False
    text = bundles.read_text(encoding="utf-8", errors="ignore")
    return str(bw_home.resolve()) not in text


def _rewrite_pairs(original: Path, copy: Path) -> list[tuple[str, str]]:
    old = str(original)
    new = str(copy)
    # Java properties files escape the path (backslashes doubled, ':' as
    # '\:'), so the plain forms above are not enough there.  Derive every
    # variant from the real roots instead of recognizing a particular file.
    return [
        (old.replace("\\", "\\\\").replace(":", "\\:"),
         new.replace("\\", "\\\\").replace(":", "\\:")),
        (old.replace("\\", "/").replace(":", "\\:"),
         new.replace("\\", "/").replace(":", "\\:")),
        (old.replace("\\", "/"), new.replace("\\", "/")),
        (old, new),
    ]


def _rewrite_text(text: str, pairs: list[tuple[str, str]]) -> tuple[str, int]:
    count = 0
    for before, after in pairs:
        if before == after:
            continue
        count += text.count(before)
        text = text.replace(before, after)
    return text, count


def _rewrite_targets(copy_root: Path) -> list[Path]:
    targets: list[Path] = []
    for eclipse in _studio_eclipses(copy_root):
        for relative in ("TIBCOBusinessStudio.ini", "configuration/config.ini"):
            path = eclipse / relative
            if path.is_file():
                targets.append(path)
    registry = _profile_registry(copy_root)
    if registry.is_dir():
        for dirpath, _dirnames, filenames in os.walk(registry):
            for filename in filenames:
                if filename.endswith(".lock"):
                    continue
                targets.append(Path(dirpath) / filename)
    # BW command wrappers (.tra) and appnode domain configs also embed the
    # installation root.  Without rewriting them a copied bwdesign/bwappnode
    # would resolve its Eclipse home and JDK from the real install.
    patterns = (
        "bw/*/bin/*.tra",
        "bw/*/domains/**/*.tra",
        "bw/*/domains/**/config.ini",
        "bw/*/domains/DomainHomes.properties",
        "thor/bin/*.tra",
    )
    for pattern in patterns:
        for path in sorted(copy_root.glob(pattern)):
            if path.is_file() and path not in targets:
                targets.append(path)
    return targets


def rewrite_copy_paths(copy_root: Path, original_root: Path) -> int:
    """Rewrite absolute references to the source install so they point at the copy."""
    pairs = _rewrite_pairs(original_root.resolve(), copy_root.resolve())
    total = 0
    for target in _rewrite_targets(copy_root):
        try:
            if target.name.endswith(".profile.gz"):
                with gzip.open(target, "rb") as handle:
                    text = handle.read().decode("utf-8")
                text, count = _rewrite_text(text, pairs)
                if count:
                    with gzip.open(target, "wb") as handle:
                        handle.write(text.encode("utf-8"))
                    total += count
            else:
                raw = target.read_bytes()
                try:
                    text = raw.decode("utf-8")
                except UnicodeDecodeError:
                    continue
                text, count = _rewrite_text(text, pairs)
                if count:
                    target.write_bytes(text.encode("utf-8"))
                    total += count
        except OSError:
            continue
    return total


def _prepare_copy_configuration(original_root: Path, copy_root: Path) -> None:
    for eclipse in _studio_eclipses(copy_root):
        config = eclipse / "configuration"
        if config.is_dir():
            for name in _CONFIG_CACHE_DIRS:
                target = config / name
                if target.is_dir():
                    fsutil.rmtree(target)
                elif target.exists():
                    target.unlink(missing_ok=True)
            for log in config.glob("*.log"):
                log.unlink(missing_ok=True)
            bundles = (config / "org.eclipse.equinox.simpleconfigurator" / "bundles.info")
            source_bundles = (original_root / config.relative_to(copy_root)
                              / "org.eclipse.equinox.simpleconfigurator" / "bundles.info")
            if source_bundles.is_file():
                bundles.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_bundles, bundles)
        for pid in eclipse.glob("pid_*"):
            if pid.is_file():
                pid.unlink(missing_ok=True)
    for pid in copy_root.glob("pid_*"):
        if pid.is_file():
            pid.unlink(missing_ok=True)


def clean_launch_caches(copy_root: Path) -> None:
    """Drop per-run Eclipse configuration caches/logs before launching Studio.

    ``bundles.info`` and the p2 profile stay intact, so the installed SWTBot
    and palette features remain registered while a fresh test bundle jar or a
    new workspace never sees stale OSGi/plugin caches from a previous run.
    """
    for eclipse in _studio_eclipses(copy_root):
        config = eclipse / "configuration"
        if not config.is_dir():
            continue
        for name in _CONFIG_CACHE_DIRS:
            target = config / name
            if target.is_dir():
                fsutil.rmtree(target)
            elif target.exists():
                target.unlink(missing_ok=True)
        for log in config.glob("*.log"):
            log.unlink(missing_ok=True)
        for pid in eclipse.glob("pid_*"):
            if pid.is_file():
                pid.unlink(missing_ok=True)


def _copy_tree(original_root: Path, copy_root: Path, log=print) -> None:
    if copy_root.exists():
        fsutil.rmtree(copy_root)
    copy_root.parent.mkdir(parents=True, exist_ok=True)
    robocopy = shutil.which("robocopy") if os.name == "nt" else None
    if robocopy:
        log(f"[studio-ui] copying {original_root} to {copy_root} (robocopy)")
        command = [robocopy, str(original_root), str(copy_root),
                   "/E", "/MT:16", "/NFL", "/NDL", "/NJH", "/NJS", "/NP", "/R:2", "/W:2"]
        proc = subprocess.run(command, capture_output=True, text=True, check=False)
        if proc.returncode >= 8:
            raise RuntimeError(
                f"robocopy failed with exit code {proc.returncode}: "
                f"{(proc.stderr or proc.stdout or '')[-2000:]}")
    else:
        log(f"[studio-ui] copying {original_root} to {copy_root}")
        shutil.copytree(original_root, copy_root)


def provision_studio_copy(bw_home: Path, home: Path | None = None, log=print) -> CopyProvisionResult:
    """Create or validate the isolated Studio copy with rewritten paths."""
    bw_home = Path(bw_home).expanduser().resolve()
    home = home or studio_ui_home()
    copy_root = studio_copy_root(bw_home, home)
    if is_copy_up_to_date(copy_root, bw_home):
        log(f"[studio-ui] reusing Studio copy {copy_root}")
        return CopyProvisionResult(copy_root=copy_root, copied=False)
    _copy_tree(bw_home, copy_root, log=log)
    _prepare_copy_configuration(bw_home, copy_root)
    rewritten = rewrite_copy_paths(copy_root, bw_home)
    marker = _marker_path(copy_root)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(source_stamp(bw_home), indent=2) + "\n", encoding="utf-8")
    log(f"[studio-ui] Studio copy ready at {copy_root} ({rewritten} path replacements)")
    return CopyProvisionResult(copy_root=copy_root, copied=True, rewritten=rewritten)


def _bundles_info(copy_root: Path) -> Path:
    launcher = _studio_launcher(copy_root)
    return launcher.parent / "configuration" / "org.eclipse.equinox.simpleconfigurator" / "bundles.info"


def swtbot_installed(copy_root: Path) -> bool:
    plugins = _studio_launcher(copy_root).parent / "plugins"
    if not plugins.is_dir():
        return False
    has_finder = any(plugins.glob("org.eclipse.swtbot.eclipse.finder_*.jar"))
    has_headless = any(plugins.glob("org.eclipse.swtbot.eclipse.junit.headless_*.jar"))
    bundles = _bundles_info(copy_root)
    text = bundles.read_text(encoding="utf-8", errors="ignore") if bundles.is_file() else ""
    return (has_finder and has_headless
            and "org.eclipse.swtbot.eclipse.finder," in text
            and "org.eclipse.swtbot.eclipse.junit.headless," in text)


def install_swtbot(copy_root: Path, home: Path | None = None, update_site: str | None = None,
                   timeout: int = 900, log=print) -> bool:
    """Install SWTBot into the copy through its own p2 profile. Returns True if installed now."""
    if swtbot_installed(copy_root):
        log("[studio-ui] SWTBot already installed in the copy")
        return False
    home = home or studio_ui_home()
    site = update_site or os.environ.get("PALETTEKIT_SWTBOT_REPO") or SWTBOT_UPDATE_SITE
    launcher = _studio_launcher(copy_root)
    log(f"[studio-ui] installing SWTBot into {copy_root} from {site}")
    command = [
        str(launcher), "-nosplash", "-application", "org.eclipse.equinox.p2.director",
        "-repository", site, "-installIU", SWTBOT_IUS, "-tag", "palettekit-studio-ui",
    ]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                              cwd=str(launcher.parent), check=False)
        output = (proc.stdout or "") + (proc.stderr or "")
        returncode = proc.returncode
    except subprocess.TimeoutExpired as exc:
        output = f"timed out after {timeout}s: {exc}"
        returncode = -1
    logs = home / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "swtbot-install.log").write_text(output, encoding="utf-8", errors="replace")
    if returncode != 0 or not swtbot_installed(copy_root):
        raise RuntimeError(
            f"SWTBot p2 installation failed (exit {returncode}); log: {logs / 'swtbot-install.log'}\n"
            + output[-3000:])
    log("[studio-ui] SWTBot installed")
    return True


def build_test_bundle(copy_root: Path, source_root: Path, home: Path | None = None,
                      log=print) -> Path:
    """Compile and package the OSGi test bundle with the copy's bundled JDK.

    Returns the jar installed into the copy's plugins directory.
    """
    from .build import _find_jre_bin

    home = home or studio_ui_home()
    source_root = Path(source_root)
    manifest = source_root / "META-INF" / "MANIFEST.MF"
    if not manifest.is_file():
        raise RuntimeError(f"test bundle manifest not found: {manifest}")
    headers = manifestmod.headers(manifest)
    symbolic = (manifestmod.get(headers, "Bundle-SymbolicName") or "").split(";")[0].strip()
    version = manifestmod.get(headers, "Bundle-Version") or "1.0.0"
    if not symbolic:
        raise RuntimeError(f"Bundle-SymbolicName missing from {manifest}")
    sources = sorted((source_root / "src").rglob("*.java"))
    if not sources:
        raise RuntimeError(f"no Java sources under {source_root / 'src'}")
    javac = _find_jre_bin(copy_root, "javac")
    jar = _find_jre_bin(copy_root, "jar")
    if not javac.is_file() or not jar.is_file():
        raise RuntimeError(f"bundled javac/jar not found under {copy_root}/tibcojre64")
    launcher = _studio_launcher(copy_root)
    eclipse = launcher.parent
    touchpoint = (copy_root / "eclipse-platform" / "bundlepool" / "1.0"
                  / "org.eclipse.equinox.p2.touchpoint.eclipse" / "plugins")
    classpath_entries: list[str] = []
    for directory in (eclipse / "plugins", touchpoint, source_root / "lib"):
        if directory.is_dir():
            classpath_entries.extend(str(jar) for jar in sorted(directory.glob("*.jar")))
    classpath = os.pathsep.join(classpath_entries)
    build_dir = home / "build" / symbolic
    classes = build_dir / "classes"
    if build_dir.exists():
        fsutil.rmtree(build_dir)
    classes.mkdir(parents=True)

    def quote(value: Any) -> str:
        # javac argument files treat backslash as an escape character; forward
        # slashes relative-safe and avoid wildcard/escape surprises on Windows.
        return '"' + str(value).replace("\\", "/").replace('"', '\\"') + '"'

    argfile = build_dir / "javac.args"
    argfile.write_text(
        "\n".join(["-d", quote(classes), "-cp", quote(classpath)]
                  + [quote(source) for source in sources]) + "\n",
        encoding="utf-8",
    )
    log(f"[studio-ui] compiling {len(sources)} test source file(s) with {javac}")
    compiled = subprocess.run([str(javac), f"@{argfile}"], capture_output=True, text=True,
                              check=False)
    if compiled.returncode != 0:
        raise RuntimeError("javac failed:\n" + (compiled.stdout or "") + (compiled.stderr or ""))
    jar_name = f"{symbolic}_{version}.jar"
    jar_path = build_dir / jar_name
    jarred = subprocess.run(
        [str(jar), "cfm", str(jar_path), str(manifest), "-C", str(classes), "."],
        capture_output=True, text=True, check=False)
    if jarred.returncode != 0:
        raise RuntimeError("jar failed:\n" + (jarred.stdout or "") + (jarred.stderr or ""))
    installed = register_plugin(copy_root, jar_path, manifest)
    log(f"[studio-ui] installed test bundle {installed}")
    return installed


def register_plugin(copy_root: Path, jar_path: Path, manifest_path: Path) -> Path:
    """Copy a bundle jar into the copy's plugins and register it in bundles.info."""
    headers = manifestmod.headers(manifest_path)
    symbolic = (manifestmod.get(headers, "Bundle-SymbolicName") or "").split(";")[0].strip()
    version = manifestmod.get(headers, "Bundle-Version") or "1.0.0"
    if not symbolic:
        raise RuntimeError(f"Bundle-SymbolicName missing from {manifest_path}")
    plugins = _studio_launcher(copy_root).parent / "plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    destination = plugins / f"{symbolic}_{version}.jar"
    shutil.copy2(jar_path, destination)
    bundles = _bundles_info(copy_root)
    lines = (bundles.read_text(encoding="utf-8", errors="ignore").splitlines()
             if bundles.is_file() else [])
    lines = [line for line in lines if not line.startswith(f"{symbolic},")]
    lines.append(f"{symbolic},{version},plugins/{destination.name},4,false")
    bundles.parent.mkdir(parents=True, exist_ok=True)
    bundles.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return destination


def install_palette_in_copy(copy_root: Path, descriptor: Path, out: Path,
                            repo_root: Path | None = None, log=print) -> str:
    """Run ``palettekit install --bw-home <copy>`` against the isolated copy."""
    repo_root = repo_root or Path(__file__).resolve().parent.parent
    script = repo_root / "bin" / "palettekit"
    command = [sys.executable, str(script), "install", "-d", str(descriptor),
               "-o", str(out), "--bw-home", str(copy_root)]
    log(f"[studio-ui] installing palette {descriptor.parent.name} into the copy")
    proc = subprocess.run(command, capture_output=True, text=True, check=False)
    output = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        raise RuntimeError(
            f"palettekit install failed for {descriptor} (exit {proc.returncode}):\n{output[-4000:]}")
    for line in output.splitlines():
        log("  " + line)
    return output


def prepare_workspace(run_dir: Path, kit_app_dir: Path,
                      project_names: list[str] | None = None) -> tuple[Path, Path]:
    """Create a fresh workspace and copy the kit app projects into ``run_dir``.

    The originals under ``kit_app_dir`` stay untouched; tests open and save the
    copies. Tests import the copies into the workspace through the workspace
    API (deterministic, no wizard dialogs).
    """
    workspace = run_dir / "workspace"
    projects_dir = run_dir / "kit-projects"
    workspace.mkdir(parents=True, exist_ok=True)
    projects_dir.mkdir(parents=True, exist_ok=True)
    if project_names is None:
        project_names = sorted(
            p.name for p in kit_app_dir.iterdir()
            if p.is_dir() and (p / ".project").is_file())
    for name in project_names:
        source = kit_app_dir / name
        if not (source / ".project").is_file():
            raise RuntimeError(f"kit project not found: {source}")
        destination = projects_dir / name
        if destination.exists():
            fsutil.rmtree(destination)
        shutil.copytree(source, destination)
    return workspace, projects_dir


def parse_tasklist(stdout: str) -> list[tuple[str, str]]:
    """Filter ``tasklist /FO CSV /NH`` output to Studio/BW processes.

    Pure helper (no subprocess) so the parsing is testable on every platform:
    returns ``(image_name, pid)`` pairs for the known Studio/BW images.
    """
    found: list[tuple[str, str]] = []
    wanted = {name.lower() for name in STUDIO_PROCESS_NAMES}
    for row in csv.reader(io.StringIO(stdout or "")):
        if len(row) < 2:
            continue
        image = row[0].strip()
        stem = image.lower()
        if stem.endswith(".exe"):
            stem = stem[:-4]
        if stem in wanted:
            found.append((image, row[1].strip()))
    return found


def running_studio_processes() -> list[tuple[str, str]]:
    """Return running Studio/BW processes as ``(image_name, pid)`` pairs."""
    if os.name != "nt":
        return []
    try:
        proc = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                              text=True, check=False)
    except OSError:
        return []
    return parse_tasklist(proc.stdout or "")


def ensure_no_studio_running() -> None:
    running = running_studio_processes()
    if running:
        listed = ", ".join(f"{name} (PID {pid})" for name, pid in running)
        raise RuntimeError(f"Business Studio/BW processes are already running: {listed}")

    # Studio processes started by an earlier run must stop before we launch.



@dataclass
class RunResult:
    returncode: int
    junit_xml: Path
    stdout_log: Path
    stderr_log: Path
    timed_out: bool
    pid: int


def launch_studio_test(copy_root: Path, workspace: Path, output_dir: Path,
                       plugin_name: str, class_name: str,
                       extra_env: dict[str, str] | None = None,
                       timeout: int = 1200, log=print) -> RunResult:
    """Launch Studio once with the SWTBot JUnit headless application."""
    ensure_no_studio_running()
    clean_launch_caches(copy_root)
    output_dir.mkdir(parents=True, exist_ok=True)
    junit_xml = output_dir / "junit.xml"
    stdout_log = output_dir / "studio.out.log"
    stderr_log = output_dir / "studio.err.log"
    if junit_xml.exists():
        junit_xml.unlink()
    launcher = _studio_launcher(copy_root)
    command = [
        str(launcher), "-nosplash", "-consoleLog",
        "-application", "org.eclipse.swtbot.eclipse.junit.headless.swtbottestapplication",
        "-testPluginName", plugin_name, "-className", class_name,
        "-data", str(workspace),
        "formatter=org.apache.tools.ant.taskdefs.optional.junit.XMLJUnitResultFormatter,"
        + str(junit_xml),
    ]
    env = dict(os.environ)
    env.update(extra_env or {})
    log(f"[studio-ui] launching Studio: {command[0]} -data {workspace}")
    timed_out = False
    with stdout_log.open("w", encoding="utf-8", errors="replace") as out_handle, \
            stderr_log.open("w", encoding="utf-8", errors="replace") as err_handle:
        process = subprocess.Popen(command, stdout=out_handle, stderr=err_handle,
                                   cwd=str(output_dir), env=env)
        pid = process.pid
        log(f"[studio-ui] Studio PID {pid}; waiting up to {timeout}s")
        try:
            returncode = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            log(f"[studio-ui] Studio timed out after {timeout}s; stopping PID {pid} tree")
            _stop_process_tree(pid)
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(timeout=30)
            returncode = process.returncode if process.returncode is not None else -1
    log(f"[studio-ui] Studio exited with code {returncode}"
        + (" (timed out)" if timed_out else ""))
    return RunResult(returncode=returncode, junit_xml=junit_xml, stdout_log=stdout_log,
                     stderr_log=stderr_log, timed_out=timed_out, pid=pid)


def _stop_process_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True, text=True, check=False)
    else:
        with contextlib.suppress(OSError):
            os.kill(pid, 15)


@dataclass
class TestCaseResult:
    classname: str
    name: str
    time: float
    status: str
    message: str = ""


@dataclass
class JUnitSummary:
    tests: int
    failures: int
    errors: int
    time: float
    cases: list[TestCaseResult] = field(default_factory=list)


def parse_junit(xml_path: Path) -> JUnitSummary | None:
    """Parse the JUnit XML written by the SWTBot/Ant formatter."""
    if not xml_path.is_file():
        return None
    try:
        root = ET.parse(xml_path).getroot()
    except (OSError, ET.ParseError):
        return None
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    if suite is None:
        return None
    cases: list[TestCaseResult] = []
    for element in suite.findall("testcase"):
        status = "passed"
        message = ""
        for tag in ("failure", "error"):
            node = element.find(tag)
            if node is not None:
                status = "failed" if tag == "failure" else "error"
                message = (node.get("message") or "") + "\n" + (node.text or "")
                message = message.strip()
                break
        try:
            elapsed = float(element.get("time") or 0)
        except ValueError:
            elapsed = 0.0
        cases.append(TestCaseResult(
            classname=element.get("classname") or "",
            name=element.get("name") or "",
            time=elapsed, status=status, message=message,
        ))
    return JUnitSummary(
        tests=int(suite.get("tests") or 0),
        failures=int(suite.get("failures") or 0),
        errors=int(suite.get("errors") or 0),
        time=float(suite.get("time") or 0),
        cases=cases,
    )


def format_summary(summary: JUnitSummary) -> str:
    lines = [f"tests={summary.tests} failures={summary.failures} "
             f"errors={summary.errors} time={summary.time:.3f}s"]
    for case in summary.cases:
        suffix = "" if case.status == "passed" else f" [{case.status}]"
        lines.append(f"  {case.classname}.{case.name}: {case.time:.3f}s{suffix}")
        if case.message:
            first = case.message.splitlines()[0] if case.message else ""
            lines.append(f"    {first[:300]}")
    return "\n".join(lines)


def make_run_dir(prefix: str = "palettekit-studio-ui-") -> Path:
    """A fresh temp directory for one Studio test run."""
    return Path(tempfile.mkdtemp(prefix=prefix))
