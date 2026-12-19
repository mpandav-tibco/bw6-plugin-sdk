"""Engine module."""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
from pathlib import Path

from . import manifest as manifestlib
from . import output
from .bwinstall import link_location
from .engine_discovery import (
    _is_java_project,
    collect_module_dirs,
    discover_osgi_framework,
)


def get_target_platform(tibco_home: Path, bw_home: str):
    """Mirrors ConfigFileGenerator.getTargetPlatform() exactly."""
    bw_home_str = str(tibco_home) + os.sep + bw_home.lstrip('/')
    bw_home_path = Path(bw_home_str)
    platform_dirs = [
        "system/hotfix/lib/common",
        "system/lib/common",
        "system/hotfix/palettes",
        "system/palettes",
        "system/hotfix/shared",
        "system/shared",
        "config/drivers/shells/jdbc.oracle.runtime/hotfix/runtime/plugins",
        "config/drivers/shells/jdbc.oracle.runtime/runtime/plugins",
        "config/drivers/shells/jdbc.mysql.runtime/hotfix/runtime/plugins",
        "config/drivers/shells/jdbc.mysql.runtime/runtime/plugins",
        "config/drivers/shells/jdbc.mariadb.runtime/hotfix/runtime/plugins",
        "config/drivers/shells/jdbc.mariadb.runtime/runtime/plugins",
        "config/drivers/shells/jdbc.db2.runtime/hotfix/runtime/plugins",
        "config/drivers/shells/jdbc.db2.runtime/runtime/plugins",
    ]

    result = []
    # plugin palettes
    if 'bwce' in bw_home.lower():
        plugin_palettes = tibco_home / 'bwce' / 'palettes'
    else:
        plugin_palettes = tibco_home / 'bw' / 'palettes'
    if plugin_palettes.exists() and plugin_palettes.is_dir():
        for plugin_dir in _get_plugin_platform_dirs(plugin_palettes):
            plugins = plugin_dir / 'plugins'
            if plugins.exists():
                result.append(plugins)

    for rel in platform_dirs:
        f = bw_home_path / rel
        if f.exists():
            result.append(f)
    return result

def _get_plugin_platform_dirs(palettes_path: Path):
    # mirrors getPluginPlatformDir: find dirs ending with "runtime"
    result = []
    try:
        for p in palettes_path.rglob('*'):
            if p.is_dir() and p.name == 'runtime':
                result.append(p)
    except OSError as exc:
        output.err(f"[palettekit] WARN: could not scan palette dirs under {palettes_path}: {exc}")
    return result

def _has_db_jar(lib_folder: Path) -> bool:
    try:
        for child in lib_folder.iterdir():
            if child.is_file() and child.name.endswith('.jar'):
                return True
            if child.is_dir() and _has_db_jar(child):
                return True
    except OSError:
        return False  # an unreadable/missing folder holds no db jar
    return False

def _start_values_map():
    # mirrors ConfigFileGenerator.getStartValuesMap()
    return {
        "com.tibco.tpcl.javax.system.exports": "",
        "com.tibco.bw.extensions.logback": "",
        "com.tibco.bw.thor.equinox.env": "",
        "com.tibco.neo.eclipse.support.osgi": "@3:start",
        "org.eclipse.osgi.compatibility.state": "",
        "com.tibco.bw.thor.runtime.tools": "@2:start",
        "com.tibco.tpcl.javax.osgi.factories": "@1:start",
        "org.eclipse.equinox.common": "@2:start",
        "com.tibco.tpcl.javax.system.exports.sun": "",
        "org.eclipse.equinox.console.jaas.fragment": "",
    }

def _get_start_value(key: str) -> str:
    m = _start_values_map()
    return m.get(key, "@start")

def _add_reference(builder: list, file: Path, key: str):
    # mirrors addReference() using Path.removeTrailingSeparator semantics
    p = str(file.resolve()).rstrip('/')
    builder.append("reference:")
    builder.append("file:")
    builder.append(p)
    builder.append(_get_start_value(key))

def add_plugins_from_dir(target: Path, builder: list, bundle_names: list):
    """Mirrors ConfigFileGenerator.addPluginsFromDir()."""
    try:
        files = sorted(target.iterdir())
    except OSError:
        return  # a missing/unreadable dir contributes no plugins
    for f in files:
        if 'DS_Store' in f.name:
            continue
        # skip driver lib folders with no db jar (datadirect exempt)
        lib_folder = f / 'lib'
        if lib_folder.exists():
            lib_abs = str(lib_folder)
            if 'com.tibco.bw.jdbc.datasourcefactory.datadirect' not in lib_abs \
                    and lib_folder.is_dir() and not _has_db_jar(lib_folder):
                continue

        split = f.name.split('_')
        base = split[0]
        is_bundle_to_start = False
        if not bundle_names:
            bundle_names.append(base)
            is_bundle_to_start = True
        else:
            found = False
            for bn in bundle_names:
                if bn is not None and bn == base:
                    is_bundle_to_start = False
                    found = True
                    break
            if not found:
                is_bundle_to_start = True
        if is_bundle_to_start and base not in bundle_names:
            bundle_names.append(base)
        # The Java code has a slightly quirky structure: it adds to list when first or when not found,
        # then checks isBundleToStart to emit. Replicate effect: emit when is_bundle_to_start.
        if is_bundle_to_start:
            if len(builder) > 0:
                builder.append(",")
            _add_reference(builder, f, base)

def _add_palette_link_bundles(tibco_home: Path, bw_home: str, builder: list, bundle_names: list):
    # Spec 3.3: include installed palette runtime bundles from ext/palettes/*.link
    bw = Path(str(tibco_home) + os.sep + bw_home.lstrip('/'))
    links = bw / 'ext' / 'palettes'
    if not links.is_dir():
        return 0
    added = 0
    for link in sorted(links.glob('*.link')):
        try:
            props = {}
            for line in link.read_text().splitlines():
                if '=' in line:
                    k, v = line.split('=', 1)
                    props[k.strip()] = v.strip()
            location = link_location(props.get('location', ''))
            plugins = location / 'runtime' / 'plugins'
            if plugins.is_dir():
                before = len(bundle_names)
                add_plugins_from_dir(plugins, builder, bundle_names)
                added += len(bundle_names) - before
        except (OSError, ValueError) as exc:  # ValueError covers undecodable link text
            output.err(f"[palettekit] WARN: could not read palette link {link}: {exc}")
    return added

def ensure_emf_bootstrap_bundle(config_dir: Path, tibco_home: Path, bw_home: str) -> Path | None:
    """Build a small bootstrap bundle that registers EMF generated packages into the
    OSGiEnabledPackageRegistry singleton fallback. Fixes headless deserialization where
    the deploy thread has no bundle thread-local set (package-not-found NPE for generated EMF packages)."""
    src_dir = config_dir / "_bootstrap_src" / "com" / "palettekit" / "engine" / "bootstrap"
    src_dir.mkdir(parents=True, exist_ok=True)
    java_src = r"""
package com.palettekit.engine.bootstrap;
import org.osgi.framework.*;
import org.eclipse.emf.ecore.*;
import java.util.*;
import java.lang.reflect.*;
import java.io.*;
import javax.xml.parsers.*;
import org.w3c.dom.*;

public class Activator implements BundleActivator, SynchronousBundleListener {
  private BundleContext ctx;
  private Object singleton;
  private Map singletonMap;

  public void start(BundleContext ctx) throws Exception {
    this.ctx = ctx;
    try {
      Class reg = Class.forName("com.tibco.tpcl.org.eclipse.emf.OSGiEnabledPackageRegistry");
      // wire service lookup context if needed
      try {
        Object mgr = null;
        ServiceReference[] refs = ctx.getServiceReferences("com.tibco.neo.component.osgi.OSGiEMFPackageRegistryManager", null);
        if (refs != null && refs.length > 0) mgr = ctx.getService(refs[0]);
        if (mgr == null) {
          try {
            Class mgrClass = Class.forName("com.tibco.neo.component.osgi.OSGiEMFPackageRegistryManager");
            ServiceReference ref = ctx.getServiceReference(mgrClass);
            if (ref != null) mgr = ctx.getService(ref);
          } catch (Throwable t) {}
        }
        if (mgr != null) {
          Method setSvc = reg.getMethod("setServiceLookupContext", new Class[]{Object.class, Class.class});
          setSvc.invoke(null, new Object[]{mgr, Bundle.class});
        }
      } catch (Throwable t) {
        System.out.println("[palettekit-bootstrap] service wiring: " + t);
      }

      Field sf = reg.getDeclaredField("singletonRegistry");
      sf.setAccessible(true);
      singleton = sf.get(null);
      singletonMap = (Map) singleton;

      int total = 0;
      Bundle[] bundles = ctx.getBundles();
      for (int i = 0; i < bundles.length; i++) {
        total += registerBundle(bundles[i]);
      }
      System.out.println("[palettekit-bootstrap] EMF singleton registry seeded: " + total + " packages from " + bundles.length + " bundles");

      // Also inject into per-bundle full registries (module thread-local uses these)
      try {
        Object mgr = null;
        ServiceReference[] refs2 = ctx.getServiceReferences("com.tibco.neo.component.osgi.OSGiEMFPackageRegistryManager", null);
        if (refs2 != null && refs2.length > 0) mgr = ctx.getService(refs2[0]);
        if (mgr == null) {
          try { Class mgrClass = Class.forName("com.tibco.neo.component.osgi.OSGiEMFPackageRegistryManager");
            ServiceReference ref2 = ctx.getServiceReference(mgrClass);
            if (ref2 != null) mgr = ctx.getService(ref2);
          } catch (Throwable t) {}
        }
        if (mgr != null) {
          materializePerBundleRegistries(mgr);
          Field ff = mgr.getClass().getDeclaredField("bundleFullPackageRegistryMap");
          ff.setAccessible(true);
          Map fullMap = (Map) ff.get(mgr);
          synchronized (fullMap) {
            for (Object v : fullMap.values()) {
              if (v instanceof Map) {
                Map breg = (Map) v;
                for (Object e : singletonMap.entrySet()) {
                  Map.Entry me = (Map.Entry) e;
                  if (!breg.containsKey(me.getKey())) breg.put(me.getKey(), me.getValue());
                }
              }
            }
          }
          System.out.println("[palettekit-bootstrap] injected packages into " + fullMap.size() + " per-bundle registries");
        } else {
          System.out.println("[palettekit-bootstrap] no OSGiEMFPackageRegistryManager service found for per-bundle injection");
        }
      } catch (Throwable t) {
        System.out.println("[palettekit-bootstrap] per-bundle inject: " + t);
      }

      ctx.addBundleListener(this);
    } catch (Throwable t) {
      System.out.println("[palettekit-bootstrap] ERROR: " + t);
      t.printStackTrace(System.out);
    }
  }

  public void stop(BundleContext ctx) throws Exception {
    try { ctx.removeBundleListener(this); } catch (Throwable t) {}
  }

  public synchronized void bundleChanged(BundleEvent ev) {
    if (ev.getType() == BundleEvent.RESOLVED || ev.getType() == BundleEvent.STARTED) {
      try { registerBundle(ev.getBundle()); injectIntoPerBundleRegistries(); } catch (Throwable t) {}
    }
  }

  private void injectIntoPerBundleRegistries() {
    try {
      Object mgr = null;
      ServiceReference[] refs2 = ctx.getServiceReferences("com.tibco.neo.component.osgi.OSGiEMFPackageRegistryManager", null);
      if (refs2 != null && refs2.length > 0) mgr = ctx.getService(refs2[0]);
      if (mgr == null) return;
      materializePerBundleRegistries(mgr);
      Field ff = mgr.getClass().getDeclaredField("bundleFullPackageRegistryMap");
      ff.setAccessible(true);
      Map fullMap = (Map) ff.get(mgr);
      synchronized (fullMap) {
        for (Object v : fullMap.values()) {
          if (v instanceof Map) {
            Map reg = (Map) v;
            for (Object e : singletonMap.entrySet()) {
              Map.Entry me = (Map.Entry) e;
              if (!reg.containsKey(me.getKey())) reg.put(me.getKey(), me.getValue());
            }
          }
        }
      }
    } catch (Throwable t) {}
  }

  private void materializePerBundleRegistries(Object mgr) {
    try {
      Method m = mgr.getClass().getMethod("getBundleEMFPackageRegistry", new Class[]{Bundle.class});
      Bundle[] all = ctx.getBundles();
      for (int i = 0; i < all.length; i++) {
        try { m.invoke(mgr, new Object[]{all[i]}); } catch (Throwable t) {}
      }
    } catch (Throwable t) {}
  }

  private int registerBundle(final Bundle b) {
    try {
      // avoid touching ourself
      java.net.URL url = b.getEntry("plugin.xml");
      if (url == null) return 0;
      InputStream in = url.openStream();
      byte[] bytes = readAll(in);
      in.close();
      String xml = new String(bytes, "UTF-8");
      if (xml.indexOf("generated_package") < 0) return 0;
      DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
      dbf.setNamespaceAware(false);
      // disable DTD/network
      try { dbf.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false); } catch (Throwable t) {}
      try { dbf.setFeature("http://xml.org/sax/features/external-general-entities", false); } catch (Throwable t) {}
      try { dbf.setFeature("http://xml.org/sax/features/external-parameter-entities", false); } catch (Throwable t) {}
      Document doc = dbf.newDocumentBuilder().parse(new ByteArrayInputStream(bytes));
      NodeList exts = doc.getElementsByTagName("extension");
      int added = 0;
      for (int i = 0; i < exts.getLength(); i++) {
        Element ext = (Element) exts.item(i);
        String point = ext.getAttribute("point");
        if (!"org.eclipse.emf.ecore.generated_package".equals(point)) continue;
        NodeList pkgs = ext.getElementsByTagName("package");
        for (int j = 0; j < pkgs.getLength(); j++) {
          Element p = (Element) pkgs.item(j);
          final String uri = p.getAttribute("uri");
          final String className = p.getAttribute("class");
          if (uri == null || uri.length() == 0 || className == null || className.length() == 0) continue;
          if (singletonMap.containsKey(uri)) continue;
          // register lazy descriptor - do NOT eagerly initialize package
          EPackage.Descriptor desc = new EPackage.Descriptor() {
            public EFactory getEFactory() {
              EPackage pkg = getEPackage();
              return pkg == null ? null : pkg.getEFactoryInstance();
            }
            public EPackage getEPackage() {
              try {
                Class c = b.loadClass(className);
                Field f = c.getField("eINSTANCE");
                return (EPackage) f.get(null);
              } catch (Throwable t) {
                System.out.println("[palettekit-bootstrap] failed to load EPackage " + uri + " -> " + className + ": " + t);
                return null;
              }
            }
          };
          singletonMap.put(uri, desc);
          added++;
          // alias base URI (e.g. .../palette/<name>/Query -> .../palette/<name>) for BWP configs that use base ns
          int slash = uri.lastIndexOf('/');
          if (slash > "http://".length()) {
            String base = uri.substring(0, slash);
            if (!singletonMap.containsKey(base) || uri.endsWith("/Query")) {
              boolean wasNew = !singletonMap.containsKey(base);
              singletonMap.put(base, desc);
              if (wasNew) added++;
            }
          }
        }
      }
      return added;
    } catch (Throwable t) {
      return 0;
    }
  }

  private static byte[] readAll(InputStream in) throws IOException {
    ByteArrayOutputStream bos = new ByteArrayOutputStream();
    byte[] buf = new byte[8192];
    int n;
    while ((n = in.read(buf)) >= 0) bos.write(buf, 0, n);
    return bos.toByteArray();
  }
}
"""
    (src_dir / "Activator.java").write_text(java_src, encoding="utf-8")

    # compile
    bw = Path(str(tibco_home) + os.sep + bw_home.lstrip('/'))
    osgi_jar = None
    for p in sorted((bw / "system" / "lib" / "common").glob("org.eclipse.osgi_*.jar")):
        osgi_jar = p
    emf_jars = list((bw / "system" / "shared").glob("com.tibco.tpcl.org.eclipse.emf_*/org.eclipse.emf.ecore_*.jar"))
    emf_common = list((bw / "system" / "shared").glob("com.tibco.tpcl.org.eclipse.emf_*/org.eclipse.emf.common_*.jar"))
    cp_parts = [str(p) for p in ([osgi_jar] if osgi_jar else []) + emf_jars + emf_common]
    if not osgi_jar or not emf_jars:
        output.err("[palettekit] WARN: cannot build EMF bootstrap bundle (missing osgi/emf jars)")
        return None
    classes_dir = config_dir / "_bootstrap_classes"
    classes_dir.mkdir(parents=True, exist_ok=True)
    javac = "javac"
    cmd = [javac, "-source", "1.8", "-target", "1.8", "-classpath", os.pathsep.join(cp_parts),
           "-d", str(classes_dir), str(src_dir / "Activator.java")]
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        # retry without -source/-target 1.8 (newer javac)
        cmd2 = [javac, "-classpath", os.pathsep.join(cp_parts), "-d", str(classes_dir), str(src_dir / "Activator.java")]
        r = subprocess.run(cmd2, capture_output=True, text=True, check=False)
        if r.returncode != 0:
            output.err("[palettekit] WARN: EMF bootstrap compile failed: " + (r.stderr or r.stdout)[-800:])
            return None

    manifest = config_dir / "_bootstrap_MANIFEST.MF"
    manifest.write_text(
        "Manifest-Version: 1.0\n"
        "Bundle-ManifestVersion: 2\n"
        "Bundle-Name: PaletteKit Engine EMF Bootstrap\n"
        "Bundle-SymbolicName: com.palettekit.engine.bootstrap\n"
        "Bundle-Version: 1.0.0.qualifier\n"
        "Bundle-Activator: com.palettekit.engine.bootstrap.Activator\n"
        "Bundle-RequiredExecutionEnvironment: JavaSE-1.8\n"
        "Import-Package: org.osgi.framework;version=\"1.3.0\",org.eclipse.emf.ecore,org.eclipse.emf.ecore.impl,org.eclipse.emf.common.util,javax.xml.parsers,org.w3c.dom\n"
        "DynamicImport-Package: *\n"
        "\n", encoding="utf-8")
    jar_path = config_dir / "com.palettekit.engine.bootstrap_1.0.0.jar"
    jar_cmd = ["jar", "cfm", str(jar_path), str(manifest), "-C", str(classes_dir), "."]
    r = subprocess.run(jar_cmd, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        output.err("[palettekit] WARN: EMF bootstrap jar failed: " + (r.stderr or r.stdout)[-400:])
        return None
    # cleanup src/classes
    import shutil
    shutil.rmtree(config_dir / "_bootstrap_src", ignore_errors=True)
    shutil.rmtree(config_dir / "_bootstrap_classes", ignore_errors=True)
    with contextlib.suppress(OSError):
        manifest.unlink()
    return jar_path

def _add_platform_bundles(config_dir: Path, tibco_home: Path, bw_home: str,
                          builder: list[str], bundle_names: list[str]) -> list[Path]:
    """Target-platform, palette-link and EMF bootstrap bundles, in plugin order."""
    targets = get_target_platform(tibco_home, bw_home)
    for target in targets:
        add_plugins_from_dir(target, builder, bundle_names)
    # installed palette bundles (spec 3.3)
    _add_palette_link_bundles(tibco_home, bw_home, builder, bundle_names)
    # EMF bootstrap (fixes headless WSDL package-registry issue)
    boot = ensure_emf_bootstrap_bundle(config_dir, tibco_home, bw_home)
    if boot:
        builder.append(",reference:file:" + boot.resolve().as_posix() + "@4:start")
        bundle_names.append("com.palettekit.engine.bootstrap")
    return targets


def _collect_all_projects(module_dirs: list[str],
                          session_projects: list[Path] | None) -> list[Path]:
    """Session projects first, then explicitly given module dirs, de-duplicated."""
    all_projects: list[Path] = []
    seen: set[Path] = set()
    for p in (session_projects or []):
        pp = Path(p).resolve()
        if pp not in seen:
            seen.add(pp)
            all_projects.append(pp)
    for p in collect_module_dirs(module_dirs):
        if p not in seen:
            seen.add(p)
            all_projects.append(p)
    return all_projects


_SKIPPED_LIB_JAR_NAMES = ('com.tibco.bw.palette.shared', 'com.tibco.xml.cxf.common')


def _add_lib_jars(project: Path, builder: list[str]) -> None:
    """Add jars under a module's lib/ folder, skipping the known non-bundle jars."""
    lib = project / 'lib'
    if not lib.is_dir():
        return
    for jar in sorted(lib.glob('*.jar')):
        name = jar.name.split('_')[0]
        if name in _SKIPPED_LIB_JAR_NAMES or name.startswith('tempbw'):
            continue
        if builder:
            builder.append(',')
        _add_reference(builder, jar, name)


def _add_project_dependencies(all_projects: list[Path], builder: list[str]) -> list[Path]:
    """Add lib jars per project; return the Java projects needing dev properties."""
    required: list[Path] = []
    for project in all_projects:
        if _is_java_project(project):
            required.append(project)
        _add_lib_jars(project, builder)
    return required


def _add_module_references(all_projects: list[Path], builder: list[str]) -> None:
    for project in all_projects:
        if builder:
            builder.append(',')
        _add_reference(builder, project, project.name)


def _write_config_ini(config_dir: Path, tibco_home: Path, bw_home: str,
                      builder: list[str]) -> tuple[Path, str]:
    config_ini = config_dir / "config.ini"
    bw_home_str = str(tibco_home) + os.sep + bw_home.lstrip('/')
    osgi_bundles = ''.join(builder)
    framework = discover_osgi_framework(tibco_home, bw_home)
    framework_ref = f"file:{framework.as_posix()}" if framework else f"file:{bw_home_str}/system/lib/common/org.eclipse.osgi_3.18.600.v20231110-1900.jar"
    props = {
        "osgi.bundles": osgi_bundles,
        "osgi.bundles.defaultStartLevel": "5",
        "osgi.install.area": f"file:{(Path(bw_home_str) / 'system/hotfix/lib/common').as_posix()}",
        "osgi.framework": framework_ref,
        "osgi.configuration.cascaded": "false",
    }
    lines = ["# Generated config (bwtestctl - mirrors ConfigFileGenerator)", ""]
    for k, v in props.items():
        val = str(v).replace("\\", "\\\\")
        lines.append(f"{k}={val}")
    config_ini.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return config_ini, osgi_bundles


def _dev_project_candidates(all_projects: list[Path], required: list[Path]) -> list[Path]:
    dev_projects = list(required)
    for project in all_projects:
        if project not in dev_projects \
                and ((project / 'target' / 'classes').exists() or (project / 'bin').exists()):
            dev_projects.append(project)
    return dev_projects


def _dev_classpath_string(bundle_classpath: str | None) -> str:
    path_string = ""
    if bundle_classpath:
        for raw_entry in bundle_classpath.split(','):
            entry = raw_entry.strip()
            if entry and entry != '.':
                path_string += ',' + entry
    return 'bin,target/classes' + path_string


def _write_dev_properties(config_dir: Path, all_projects: list[Path],
                          required: list[Path]) -> tuple[Path, list[Path]]:
    dev = config_dir / "dev.properties"
    dlines = ["# dev properties (palettekit - mirrors ConfigFileGenerator)", "@ignoredot@=true"]
    dev_projects = _dev_project_candidates(all_projects, required)
    for req in dev_projects:
        path_string = _dev_classpath_string(_read_bundle_classpath(req))
        name = _read_manifest_symbolic_name(req)
        dlines.append(f"{name}={path_string}")
    dev.write_text("\n".join(dlines) + "\n", encoding="utf-8")
    return dev, dev_projects


def generate_config(config_dir: Path, tibco_home: Path, bw_home: str, module_dirs: list[str], session_projects: list[Path] | None = None):
    """Mirrors ConfigFileGenerator.generateConfig().

    session_projects: optional list of all project dirs in the reactor/session (bwmodule+bwear+others);
                      used to include module dirs and dev.properties like the plugin does.
    module_dirs: module dirs passed explicitly (--module-dir). Also included.
    """
    config_dir.mkdir(parents=True, exist_ok=True)

    builder: list[str] = []  # list of string fragments
    bundle_names: list[str] = []

    targets = _add_platform_bundles(config_dir, tibco_home, bw_home, builder, bundle_names)
    # Collect module projects (bwmodule/bwear analogue: provided dirs are modules);
    # the plugin inspects session projects and also resolves deps.
    all_projects = _collect_all_projects(module_dirs, session_projects)
    # Add dependencies (best-effort: lib/*.jar deps; the plugin resolves Maven deps).
    required_dev_properties_projects = _add_project_dependencies(all_projects, builder)
    _add_module_references(all_projects, builder)
    config_ini, osgi_bundles = _write_config_ini(config_dir, tibco_home, bw_home, builder)
    dev, dev_projects = _write_dev_properties(
        config_dir, all_projects, required_dev_properties_projects)

    return config_ini, dev, {
        'target_platform_dirs': [str(p) for p in targets],
        'bundle_count': osgi_bundles.count('reference:'),
        'module_count': len(all_projects),
        'dev_projects': [p.name for p in dev_projects],
    }

_PROPERTY_ESCAPES = {"t": "\t", "n": "\n", "r": "\r", "f": "\f"}


def unescape_osgi_entry(entry: str) -> str:
    """Decode a Java-properties escaped ``osgi.bundles`` entry.

    Studio writes ``reference\\:file\\:/path``; framework-generated configs use
    plain ``reference:file:/path``. Both mean the same thing.
    """
    out = []
    i = 0
    while i < len(entry):
        char = entry[i]
        if char == "\\" and i + 1 < len(entry):
            nxt = entry[i + 1]
            if nxt == "u" and i + 5 < len(entry):
                try:
                    out.append(chr(int(entry[i + 2:i + 6], 16)))
                    i += 6
                    continue
                except ValueError:
                    pass
            out.append(_PROPERTY_ESCAPES.get(nxt, nxt))
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def _entry_path(entry: str) -> Path:
    """Return the bundle path referenced by an osgi.bundles entry."""
    raw = unescape_osgi_entry(entry).split("@")[0]
    if raw.startswith("reference:file:"):
        raw = raw[len("reference:file:"):]
    return Path(raw)


def _is_stale_bw_application_dir(raw: Path) -> bool:
    """True for a referenced project dir whose manifest declares a BW application."""
    if not raw.is_dir():
        return False
    mf = raw / "META-INF" / "MANIFEST.MF"
    return mf.is_file() and "TIBCO-BW-Application" in mf.read_text(errors="ignore")


def _should_drop_entry(raw: Path, app_paths: list[Path], app_names: set[str],
                       ws: Path | None) -> bool:
    try:
        resolved = raw.resolve()
    except OSError:
        resolved = raw
    if resolved in app_paths:
        return True
    if ws is not None:
        try:
            resolved.relative_to(ws)
            return True
        except (ValueError, OSError):
            pass
    if raw.name.split('_')[0] in app_names:
        return True
    # Stale BW application projects from another workspace are not platform
    # bundles: drop any referenced project directory declaring one.
    return _is_stale_bw_application_dir(raw)


def _filter_existing_entries(existing: list[str], app_projects: list[Path],
                             app_paths: list[Path], app_names: set[str],
                             ws: Path | None) -> tuple[list[str], int]:
    """Keep existing entries except ones pointing at workspace apps being replaced."""
    kept: list[str] = []
    removed = 0
    for entry in existing:
        raw = _entry_path(entry)
        drop = _should_drop_entry(raw, app_paths, app_names, ws) if app_projects else False
        if drop:
            removed += 1
            continue
        kept.append(entry)
    return kept, removed


def _link_plugins_dir(link: Path) -> Path:
    props: dict[str, str] = {}
    for line in link.read_text().splitlines():
        if '=' in line:
            k, v = line.split('=', 1)
            props[k.strip()] = v.strip()
    return link_location(props.get('location', '')) / 'runtime' / 'plugins'


def _add_palette_plugin_items(plugins: Path, kept: list[str], names: set[str]) -> int:
    added = 0
    for item in sorted(plugins.iterdir()):
        if item.name.startswith('.'):
            continue
        name = _bundle_name_for_path(item)
        if name in names:
            continue
        names.add(name)
        kept.append(_ref_for_path(item))
        added += 1
    return added


def _add_palette_link_entries(tibco_home: Path, bw_home: str, kept: list[str],
                              names: set[str]) -> int:
    bw = Path(str(tibco_home) + os.sep + bw_home.lstrip('/'))
    links = bw / 'ext' / 'palettes'
    if not links.is_dir():
        return 0
    palette_added = 0
    for link in sorted(links.glob('*.link')):
        plugins = _link_plugins_dir(link)
        if plugins.is_dir():
            palette_added += _add_palette_plugin_items(plugins, kept, names)
    return palette_added


def _append_bootstrap_entry(config_dir: Path, tibco_home: Path, bw_home: str,
                            kept: list[str], names: set[str]) -> None:
    boot = ensure_emf_bootstrap_bundle(config_dir, tibco_home, bw_home)
    if boot and "com.palettekit.engine.bootstrap" not in names:
        names.add("com.palettekit.engine.bootstrap")
        kept.append("reference:file:" + boot.resolve().as_posix() + "@4:start")


def _append_app_project_entries(app_projects: list[Path], kept: list[str],
                                names: set[str]) -> None:
    for p in app_projects:
        name = _manifest_name(p)
        if name in names:
            continue
        names.add(name)
        kept.append('reference:file:' + p.resolve().as_posix() + _get_start_value(name))


def _write_extended_config(config_dir: Path, lines: list[str], kept: list[str],
                           app_projects: list[Path]) -> tuple[Path, Path]:
    ini = ('osgi.bundles=' + ','.join(kept) + '\n' +
           '\n'.join(line for line in lines if not line.startswith('osgi.bundles=')) + '\n')
    (config_dir / 'config.ini').write_text(ini)
    dev_lines = ['@ignoredot@=true']
    for p in app_projects:
        dev_lines.append(f"{_manifest_name(p)}={p.resolve().as_posix()}")
    (config_dir / 'dev.properties').write_text('\n'.join(dev_lines) + '\n')
    return config_dir / 'config.ini', config_dir / 'dev.properties'


def _extend_base_config(base_config: Path, config_dir: Path, app_projects: list[Path],
                        tibco_home: Path, bw_home: str, workspace: Path | None = None):
    """Extend an existing Studio/AppNode config.ini with palette bundles + app projects.

    Workspace application bundles (including ones from a previous launch) are
    removed so only the requested *app_projects* are deployed.
    """
    config_dir.mkdir(parents=True, exist_ok=True)
    lines = base_config.read_text().splitlines()
    base = next((line.split('=', 1)[1] for line in lines if line.startswith('osgi.bundles=')), '')
    existing = [entry for entry in base.split(',') if entry]
    app_paths = [p.resolve() for p in app_projects]
    app_names = {_manifest_name(p) for p in app_projects}
    ws = workspace.resolve() if workspace else None
    kept, removed = _filter_existing_entries(existing, app_projects, app_paths, app_names, ws)
    names = {_name_from_reference(e) for e in kept}
    palette_added = _add_palette_link_entries(tibco_home, bw_home, kept, names)
    _append_bootstrap_entry(config_dir, tibco_home, bw_home, kept, names)
    _append_app_project_entries(app_projects, kept, names)
    config_ini, dev_properties = _write_extended_config(config_dir, lines, kept, app_projects)
    return config_ini, dev_properties, {
        'palette_added': palette_added, 'bundles': len(kept), 'removed': removed}

def _bundle_name_for_path(path: Path) -> str:
    return manifestlib.symbolic_name(path) or path.name.split('_')[0]

def _ref_for_path(path: Path) -> str:
    name = _bundle_name_for_path(path)
    return 'reference:file:' + path.resolve().as_posix() + _get_start_value(name)

def _name_from_reference(entry: str) -> str:
    return _bundle_name_for_path(_entry_path(entry))


_read_manifest = manifestlib.headers
_merge_header = manifestlib.merge
_fold_header = manifestlib.fold

def stage_app_projects(app_projects, target_root: Path):
    """Copy BW app projects and add WSDL/core-model wiring for headless BPEL init."""
    target_root.mkdir(parents=True, exist_ok=True)
    staged = []
    for project in app_projects:
        target = target_root / project.name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(project, target)
        manifest = target / 'META-INF' / 'MANIFEST.MF'
        if manifest.is_file():
            headers = _read_manifest(manifest)
            if any(h[0].lower() == 'tibco-bw-applicationmodule' for h in headers):
                _merge_header(headers, 'Import-Package', 'org.eclipse.wst.wsdl')
                _merge_header(headers, 'Require-Bundle', 'com.tibco.bw.core.model')
                manifest.write_text('\n'.join(_fold_header(n, v) for n, v in headers) + '\n')
        staged.append(target)
    return staged

def _read_manifest_symbolic_name(project_dir: Path) -> str:
    return manifestlib.symbolic_name(project_dir) or project_dir.name

def _read_bundle_classpath(project_dir: Path):
    return manifestlib.get(manifestlib.headers(project_dir), 'Bundle-ClassPath')

def _manifest_name(project_dir: Path) -> str:
    return manifestlib.symbolic_name(project_dir) or project_dir.name

