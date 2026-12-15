"""Discovery of the BusinessWorks runtime, launcher and JRE."""

from __future__ import annotations

import os
import platform
from pathlib import Path

from .errors import EngineConfigurationError


def detect_os():
    s = platform.system().lower()
    if s.startswith("win"):
        return "win"
    if s.startswith("darwin") or s.startswith("mac"):
        return "mac"
    return "unix"

def find_one(patterns, base: Path):
    # return first existing match by glob pattern list (ordered)
    for pat in patterns:
        hits = sorted(base.glob(pat))
        if hits:
            return hits[-1]  # newest by name
    return None

def discover_launcher(tibco_home: Path, bw_home: str = ""):
    # plugin template hardcodes this path; real installs may vary by version
    bw = (tibco_home / bw_home.lstrip("/")) if bw_home else None
    roots = []
    if bw:
        roots += [bw, bw.parent, bw.parent.parent]
    roots += [tibco_home]
    candidates = []
    for r in roots:
        candidates += [
            r / "eclipse-platform/bundlepool/1.0/org.eclipse.equinox.p2.touchpoint.eclipse/plugins",
            r / "tools/p2director/eclipse/plugins",
        ]
    for c in candidates:
        if c.is_dir():
            jars = sorted(c.glob("org.eclipse.equinox.launcher_*.jar"))
            if jars:
                return jars[-1]
    # fallback: search scoped
    for root in roots:
        if root and root.exists():
            hits = sorted(root.glob("**/org.eclipse.equinox.launcher_*.jar"))
            if hits:
                return hits[-1]
    return None

def discover_osgi_framework(tibco_home: Path, bw_home: str):
    # plugin hardcodes system/lib/common/org.eclipse.osgi_<ver>.jar
    bw = tibco_home / bw_home.lstrip("/")
    candidates = [
        bw / "system/lib/common",
        bw / "system/hotfix/lib/common",
    ]
    for c in candidates:
        if c.is_dir():
            jars = sorted(c.glob("org.eclipse.osgi_*.jar"))
            if jars:
                return jars[-1]
    hits = sorted(bw.glob("**/org.eclipse.osgi_*.jar"))
    return hits[-1] if hits else None

def discover_java(tibco_home: Path, os_name: str, bw_home: str = ""):
    # mirror template: %%TIBCO_HOME%%/tibcojre64/17/.../bin/java (but also look under bw_home and parents)
    bw = (tibco_home / bw_home.lstrip("/")) if bw_home else None
    roots = []
    if bw:
        roots.append(bw)
        # also try parent dirs (e.g. bw6/6.x/bw/6.x nested layouts)
        for parent in [bw.parent, bw.parent.parent, bw.parent.parent.parent]:
            if parent.exists():
                roots.append(parent)
    roots.append(tibco_home)
    if os_name == "win":
        rels = ["tibcojre64/17/bin/java.exe", "tibcojre64/11/bin/java.exe"]
    elif os_name == "mac":
        rels = ["tibcojre64/17/Contents/Home/bin/java", "tibcojre64/11/Contents/Home/bin/java"]
    else:
        rels = ["tibcojre64/17/bin/java", "tibcojre64/11/bin/java"]
    for root in roots:
        for r in rels:
            p = root / r
            if p.exists():
                return p
    # fallback: whatever java on PATH
    from shutil import which
    w = which("java")
    return Path(w) if w else None

def find_studio_sources(workspace: Path):
    ws = Path(workspace).resolve()
    launch = ws / '.com.tibco.bw.rad' / 'BWApplication.launch'
    config = ws / '.metadata' / '.plugins' / 'org.eclipse.pde.core' / 'BWApplication' / 'config.ini'
    runtime_target = ws / '.com.tibco.bw.rad' / 'runtime.target'
    return {'launch': launch if launch.exists() else None,
            'config': config if config.exists() else None,
            'runtime_target': runtime_target if runtime_target.exists() else None}

def find_appnode_config(bw_home_path: Path):
    # spec 1b: AppNode config is a source; prefer defaultdomain/defaultappspace/defaultappnode
    candidates = sorted(bw_home_path.glob('domains/*/appspaces/*/appnodes/*/config.ini'))
    if not candidates:
        return None
    for c in candidates:
        s = str(c)
        if 'defaultdomain' in s and 'defaultappspace' in s and 'defaultappnode' in s:
            return c
    return candidates[0]

def discover_bw_projects(workspace: Path):
    """Discover BW module/application project dirs under a workspace (mirrors session project scan)."""
    projects: list[Path] = []
    workspace = Path(workspace).resolve()
    if not workspace.exists():
        return projects
    candidates = [workspace] + [p for p in workspace.iterdir() if p.is_dir()]
    for p in candidates:
        mf = p / 'META-INF' / 'MANIFEST.MF'
        dot = p / '.project'
        if mf.exists():
            try:
                content = mf.read_text(errors='ignore')
                if 'TIBCO-BW-' in content or 'com.tibco.bw.' in content:
                    projects.append(p)
                    continue
            except OSError:
                # Unreadable optional marker: cannot confirm a BW project, skip it.
                pass
        if dot.exists():
            try:
                content = dot.read_text(errors='ignore')
                if 'com.tibco.bw' in content or 'com.tibco.zion' in content:
                    projects.append(p)
            except OSError:
                # Unreadable optional marker: cannot confirm a BW project, skip it.
                pass
    return sorted(set(projects), key=lambda x: x.name)

def select_source(args, bw_home_path: Path):
    explicit = getattr(args, 'source', 'auto') or 'auto'
    workspace = Path(args.workspace).expanduser() if getattr(args, 'workspace', None) else None
    studio = find_studio_sources(workspace) if workspace else {}
    appnode = find_appnode_config(bw_home_path)
    if explicit == 'studio':
        if not workspace:
            raise EngineConfigurationError('--workspace is required for --source studio')
        return 'studio', studio
    if explicit == 'appnode':
        if not appnode:
            raise EngineConfigurationError('no AppNode config.ini found under BW home')
        return 'appnode', {'config': appnode}
    if explicit == 'maven':
        root = workspace or Path(getattr(args, 'project_dir', '.') or '.')
        return 'maven', {'maven_root': str(Path(root).resolve())}
    if explicit == 'scan':
        return 'scan', {}
    # auto: studio config > appnode > maven(pom.xml) > scan
    if workspace and studio.get('config'):
        return 'studio', studio
    if appnode:
        return 'appnode', {'config': appnode}
    maven_root = workspace or (Path(args.project_dir) if getattr(args, 'project_dir', None) else None)
    if maven_root and (Path(maven_root) / 'pom.xml').exists():
        return 'maven', {'maven_root': str(Path(maven_root).resolve())}
    if workspace and studio.get('runtime_target'):
        return 'scan', studio
    return 'scan', {}

def auto_detect_tibco_home(explicit: str = ""):
    if explicit:
        return explicit
    env = os.environ.get('TIBCO_HOME')
    if env:
        return env
    for c in [Path.home() / 'tibco_home', Path('/opt/tibco'), Path('/Applications/tibco')]:
        if c.exists():
            return str(c)
    return ""

def auto_detect_bw_home(tibco_home: str, explicit: str = ""):
    if explicit:
        # If explicit was passed, prefer it when it exists; otherwise fall back to auto-detect.
        if tibco_home:
            p = Path(tibco_home) / explicit.lstrip("/")
            if p.exists():
                return explicit
        else:
            return explicit
    if not tibco_home:
        return explicit or ""
    th = Path(tibco_home)
    # Find a BW home that actually contains system/lib/common (the layout the plugin expects)
    candidates = []
    for pattern in ['bw6/*/bw/*', 'bw6/*', 'bw/*/*', 'bw/*', 'bwce/*']:
        for p in th.glob(pattern):
            if p.is_dir() and (p / 'system' / 'lib' / 'common').is_dir():
                candidates.append(p)
    if candidates:
        # pick the lexicographically last (newest version)
        best = sorted(candidates)[-1]
        try:
            return str(best.relative_to(th))
        except ValueError:
            return str(best)
    # fallback to old behavior
    for pattern in ['bw6/*/bw', 'bw6/*', 'bw/*/bw', 'bw/*']:
        hits = sorted([p for p in th.glob(pattern) if p.is_dir()])
        if hits:
            best = hits[-1]
            try:
                return str(best.relative_to(th))
            except ValueError:
                return str(best)
    return explicit or ""

def collect_module_dirs(module_dirs: list[str]):
    """Return resolved module dirs (bwmodule/bwear) that exist."""
    result = []
    for m in module_dirs:
        p = Path(m).resolve()
        if p.exists() and p.is_dir():
            result.append(p)
    return result

def _is_java_project(project_dir: Path) -> bool:
    # mirrors isJavaProject() by checking .project natures
    dot = project_dir / '.project'
    if not dot.exists():
        return False
    try:
        import xml.etree.ElementTree as ET
        tree = ET.parse(dot)
        for nature in tree.iter():
            if nature.tag.endswith('nature') and nature.text and nature.text.strip() == 'org.eclipse.jdt.core.javanature':
                return True
    except (OSError, ET.ParseError):
        # Optional .project file is missing/unreadable/malformed: not a Java project.
        pass
    return False

def _module_property(project_dir: Path, name: str, default: str = "") -> str:
    # read simple key=value from a module's build.properties/pom-like hints not available;
    # but BW modules commonly have .config or build.properties. We check build.properties.
    bp = project_dir / 'build.properties'
    if bp.exists():
        for line in bp.read_text(errors='ignore').splitlines():
            line = line.strip()
            if line.startswith(name + '='):
                return line.split('=', 1)[1].strip()
    return default

