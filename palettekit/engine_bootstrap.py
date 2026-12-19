"""Build the EMF bootstrap OSGi bundle (Activator source, compile and jar steps)."""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
from pathlib import Path

from .engine_control import eprint

ACTIVATOR_SOURCE = r"""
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

MANIFEST = (
    "Manifest-Version: 1.0\n"
    "Bundle-ManifestVersion: 2\n"
    "Bundle-Name: PaletteKit Engine EMF Bootstrap\n"
    "Bundle-SymbolicName: com.palettekit.engine.bootstrap\n"
    "Bundle-Version: 1.0.0.qualifier\n"
    "Bundle-Activator: com.palettekit.engine.bootstrap.Activator\n"
    "Bundle-RequiredExecutionEnvironment: JavaSE-1.8\n"
    "Import-Package: org.osgi.framework;version=\"1.3.0\",org.eclipse.emf.ecore,org.eclipse.emf.ecore.impl,org.eclipse.emf.common.util,javax.xml.parsers,org.w3c.dom\n"
    "DynamicImport-Package: *\n"
    "\n"
)


def write_activator_source(config_dir: Path) -> Path:
    """Write Activator.java under the config dir and return its path."""
    src_dir = config_dir / "_bootstrap_src" / "com" / "palettekit" / "engine" / "bootstrap"
    src_dir.mkdir(parents=True, exist_ok=True)
    java_path = src_dir / "Activator.java"
    java_path.write_text(ACTIVATOR_SOURCE, encoding="utf-8")
    return java_path


def compiler_classpath(bw: Path) -> list[str] | None:
    """Return the javac classpath entries, or None when OSGi/EMF jars are missing."""
    osgi_jar = None
    for p in sorted((bw / "system" / "lib" / "common").glob("org.eclipse.osgi_*.jar")):
        osgi_jar = p
    emf_jars = list((bw / "system" / "shared").glob(
        "com.tibco.tpcl.org.eclipse.emf_*/org.eclipse.emf.ecore_*.jar"))
    emf_common = list((bw / "system" / "shared").glob(
        "com.tibco.tpcl.org.eclipse.emf_*/org.eclipse.emf.common_*.jar"))
    if not osgi_jar or not emf_jars:
        return None
    return [str(p) for p in [osgi_jar] + emf_jars + emf_common]


def compile_activator(java_path: Path, cp_parts: list[str], classes_dir: Path) -> bool:
    """Compile Activator.java with javac; return False (after warning) on failure."""
    javac = "javac"
    classpath = os.pathsep.join(cp_parts)
    cmd = [javac, "-source", "1.8", "-target", "1.8", "-classpath", classpath,
           "-d", str(classes_dir), str(java_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if r.returncode == 0:
        return True
    # retry without -source/-target 1.8 (newer javac)
    cmd2 = [javac, "-classpath", classpath, "-d", str(classes_dir), str(java_path)]
    r = subprocess.run(cmd2, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        eprint("[palettekit] WARN: EMF bootstrap compile failed: " + (r.stderr or r.stdout)[-800:])
        return False
    return True


def build_jar(config_dir: Path, classes_dir: Path) -> Path | None:
    """Create the bootstrap jar and clean up the temporary sources/classes."""
    manifest = config_dir / "_bootstrap_MANIFEST.MF"
    manifest.write_text(MANIFEST, encoding="utf-8")
    jar_path = config_dir / "com.palettekit.engine.bootstrap_1.0.0.jar"
    jar_cmd = ["jar", "cfm", str(jar_path), str(manifest), "-C", str(classes_dir), "."]
    r = subprocess.run(jar_cmd, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        eprint("[palettekit] WARN: EMF bootstrap jar failed: " + (r.stderr or r.stdout)[-400:])
        return None
    shutil.rmtree(config_dir / "_bootstrap_src", ignore_errors=True)
    shutil.rmtree(classes_dir, ignore_errors=True)
    with contextlib.suppress(OSError):
        manifest.unlink()
    return jar_path
