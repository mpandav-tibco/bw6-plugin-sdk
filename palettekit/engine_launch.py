"""Engine module."""

from __future__ import annotations

import json
import os
import platform
import re
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from .engine_control import READY_TOKEN, READY_TEXT, IMPAIRED_TOKEN
from .engine_config import (_bundle_name_for_path, _extend_base_config,
                            generate_config, stage_app_projects)
from .errors import EngineConfigurationError

from .engine_discovery import (auto_detect_bw_home, auto_detect_tibco_home,
                               detect_os, discover_java, discover_launcher,
                               discover_bw_projects, find_appnode_config,
                               find_studio_sources, select_source)


_LOG_LOGGER = re.compile(
    r'(<logger\s+name="com\.tibco\.bw\.palette\.generalactivities\.Log")(\s*>.*?)'
    r'<appender-ref\s+ref="APPLICATION-FILE"\s*/>', re.S)


def write_console_logback(config_dir: Path, tibco_home: Path, bw_home: str) -> Path | None:
    """Copy BW's logback.xml with the Log activity sent to the console.

    BW's own file routes the Log activity to a per-application log file, so a
    headless run would otherwise show nothing for it. Returns None when the BW
    file is missing or has an unexpected shape (the engine then keeps BW's).
    """
    source = Path(str(tibco_home) + os.sep + bw_home.lstrip("/")) / "config" / "design" / "logback" / "logback.xml"
    try:
        text = source.read_text(encoding="utf-8")
    except OSError:
        return None
    patched, count = _LOG_LOGGER.subn(
        r'\1 additivity="false"\2<appender-ref ref="STDOUT"/>', text, count=1)
    if not count:
        return None
    target = Path(config_dir) / "logback.xml"
    target.write_text(patched, encoding="utf-8")
    return target


def default_template(os_name: str):
    # Mirrors the plugin's bundled environment.properties (same flags/order).
    common = [
        "-Dbw.appnode=BWEclipseAppNode",
        "-Xms256m",
        "-Xmx2048m",
        "-Dorg.eclipse.emf.ecore.EPackage.Registry.INSTANCE=com.tibco.tpcl.org.eclipse.emf.OSGiEnabledPackageRegistry",
        "-Dosgi.bundles.defaultStartLevel=5",
        "-Dosgi.compatibility.bootdelegation=true",
        "-Dosgi.contextClassLoaderParent=ext",
        "-Dosgi.parentClassloader=ext",
        "-Dorg.osgi.framework.system.packages=org.osgi.framework",
        "-Dorg.osgi.framework.startlevel.beginning=10",
        "-Dosgi.classloader.copy.natives=true",
        "-Dosgi.classloader.type=parallel",
        "-Dosgi.bundlefile.limit=20",
        "-Declipse.stateSaveDelayInterval=10000",
        "-Declipse.ignoreApp=true",
        "-Dosgi.noShutdown=true",
        "-Dorg.osgi.service.http.port=%%ENGINE_DEBUG_PORT%%",
        "-Djava.locale.providers=COMPAT,CLDR,SPI",
        "-Dbw.engine.enable.audit.events=true",
        "-Dtest.target.path=/target/site",
        "-Dlogback.configurationFile=%%TIBCO_HOME%%/%%BW_HOME%%/config/design/logback/logback.xml",
        "-DTIBCO_HOME=%%TIBCO_HOME%%",
        "-DBW_HOME=%%TIBCO_HOME%%/%%BW_HOME%%",
        "-Dbw.governance.enabled=false",
        # Java 17 module access used by BW/JAXB (same set as the Studio launch template)
        "--add-opens=java.management/sun.management=ALL-UNNAMED",
        "--add-exports=java.base/sun.security.ssl=ALL-UNNAMED",
        "--add-exports=java.base/com.sun.crypto.provider=ALL-UNNAMED",
        "--add-exports=java.management/com.sun.jmx.mbeanserver=ALL-UNNAMED",
        "--add-opens=java.base/java.lang=ALL-UNNAMED",
        "--add-opens=java.base/java.io=ALL-UNNAMED",
        "--add-opens=java.base/jdk.internal.loader=ALL-UNNAMED",
        "--add-opens=java.base/sun.security.ssl=ALL-UNNAMED",
        "--add-opens=java.base/sun.security.util=ALL-UNNAMED",
        "--add-opens=java.naming/com.sun.jndi.ldap=ALL-UNNAMED",
        "--add-exports=java.security.jgss/sun.security.krb5=ALL-UNNAMED",
        "--add-exports=java.security.jgss/sun.security.krb5.internal=ALL-UNNAMED",
        "--add-exports=java.security.jgss/sun.security.krb5.internal.crypto=ALL-UNNAMED",
        "--add-opens=java.security.jgss/sun.security.krb5=ALL-UNNAMED",
        "-classpath",
        "%%LAUNCHER_JAR%%",
        "org.eclipse.equinox.launcher.Main",
        "-dev",
        "file:%%CONFIG_DIR%%/dev.properties",
        "-configuration",
        "file:%%CONFIG_DIR%%",
        "-os", os_name if os_name != "mac" else "macosx",
        "-ws", {"mac": "cocoa", "win": "win32"}.get(os_name, "gtk"),
        "-arch", "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64",
        "-nl", "en_US",
        "-consoleLog",
        "-console",
        "-clean",
    ]
    return common

def build_launch_config(args, config_dir: Path):
    os_name = detect_os()
    # Demo/override: allow supplying an explicit engine command (used to prove orchestration
    # with a mock engine, or to wrap a real engine). When set, we skip TIBCO resolution.
    if getattr(args, "engine_cmd", None):
        import shlex
        argv = shlex.split(args.engine_cmd)
        return argv, {"java": argv[0] if argv else "", "launcher": "(engine-cmd override)", "os": os_name,
                      "tibco_home": args.tibco_home or "", "bw_home": args.bw_home, "config_dir": str(config_dir)}

    tibco_home = Path(args.tibco_home).resolve()
    bw_home = args.bw_home  # relative to tibco home, e.g. "bw/6.x"
    java = discover_java(tibco_home, os_name, bw_home)
    launcher = discover_launcher(tibco_home, bw_home)
    if java is None:
        raise EngineConfigurationError("could not locate tibcojre/java under TIBCO_HOME")
    if launcher is None:
        raise EngineConfigurationError("could not locate org.eclipse.equinox.launcher_*.jar under TIBCO_HOME")

    props = {
        "%%TIBCO_HOME%%": str(tibco_home),
        "%%BW_HOME%%": bw_home,
        "%%CONFIG_DIR%%": str(config_dir),
        "%%ENGINE_DEBUG_PORT%%": str(args.port),
        "%%LAUNCHER_JAR%%": str(launcher),
    }

    argv = [str(java)] + default_template(os_name)

    # inject skip-init / mock flags like the plugin does (before -classpath)
    extras = []
    if args.skip_init_main:
        extras.append("-Dbw.unittest.skipinit.mainprocessactivities=true")
    if args.skip_init_non_test:
        extras.append("-Dbw.unittest.skipinit.allnontestprocessactivities=true")
    if args.independent_startup:
        extras.append("-Dbw.independent.component.startup=true")
    if extras:
        # insert before -classpath
        idx = argv.index("-classpath")
        argv[idx:idx] = extras

    def subst(s):
        for k, v in props.items():
            s = s.replace(k, v)
        return s

    argv = [subst(x) for x in argv]

    # Test mode makes the engine run processes only on request from the /bwut
    # test runner, so process starters (timers, listeners) never fire. Turn it
    # on only for runs that execute a .bwt suite.
    mode = []
    if getattr(args, "test_mode", False) or getattr(args, "suite_xml", None):
        mode = ["-Dengine.test.mode=true", "-Dbw.mavenTesting.enabled=true"]
    logback = write_console_logback(config_dir, tibco_home, bw_home)
    if logback is not None:
        mode.append("-Dlogback.configurationFile=" + str(logback).replace("\\", "/"))
    if mode:
        idx = argv.index("-classpath")
        argv[idx:idx] = mode

    # allow custom jvm/engine args file (like customArgEngine), appended before -classpath
    if args.custom_args_file:
        extra_lines = [l.strip() for l in Path(args.custom_args_file).read_text().splitlines()
                       if l.strip() and not l.strip().startswith("#")]
        idx = argv.index("-classpath")
        argv[idx:idx] = extra_lines

    return argv, {"java": str(java), "launcher": str(launcher), "os": os_name,
                  "tibco_home": str(tibco_home), "bw_home": bw_home, "config_dir": str(config_dir)}

def wait_for_ready_app(proc: subprocess.Popen, timeout_minutes: float, app_names: list[str]):
    """Wait for BW app ready. If app_names given, require matching app; also detect impaired."""
    deadline = time.time() + timeout_minutes * 60
    ready = False
    impaired = False
    impaired_line = ''
    ready_line = ''
    assert proc.stdout is not None
    while True:
        line = proc.stdout.readline()
        if line:
            sys.stdout.write(line)
            sys.stdout.flush()
            if READY_TOKEN in line and READY_TEXT in line:
                if app_names:
                    if any(name in line for name in app_names):
                        ready = True
                        ready_line = line.strip()
                        return ready, impaired, ready_line, impaired_line
                else:
                    ready = True
                    ready_line = line.strip()
                    return ready, impaired, ready_line, impaired_line
            if IMPAIRED_TOKEN in line and 'impaired' in line.lower():
                impaired = True
                impaired_line = line.strip()
        else:
            if proc.poll() is not None:
                return ready, impaired, ready_line, impaired_line
            if time.time() > deadline:
                return ready, impaired, ready_line, impaired_line
            time.sleep(0.1)

def _write_engine_descriptor(path: Path, *, source: str, source_info: dict, tibco_home: Path, bw_home: str, config_dir: Path, argv: list[str], app_projects: list[Path], port: int):
    desc = {
        "version": 1,
        "source": source,
        "source_info": {k: str(v) for k, v in source_info.items() if v},
        "tibco_home": str(tibco_home),
        "bw_home": bw_home,
        "port": port,
        "config_dir": str(config_dir),
        "config_ini": str(config_dir / "config.ini"),
        "dev_properties": str(config_dir / "dev.properties"),
        "launch_argv": argv,
        "apps": [str(p) for p in app_projects],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(desc, indent=2) + "\n", encoding="utf-8")
    return path

def _load_engine_descriptor(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

