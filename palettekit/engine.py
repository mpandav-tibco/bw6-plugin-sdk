"""Headless BW engine entrypoint (facade).

The implementation is split across engine_discovery/config/control/launch.
This module keeps the stable import surface used by the CLI and tests.
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from .engine_config import generate_config, stage_app_projects, _bundle_name_for_path, _extend_base_config
from .engine_control import READY_TOKEN, READY_TEXT, IMPAIRED_TOKEN, eprint, wait_for_ready
from .engine_discovery import (
    auto_detect_bw_home, auto_detect_tibco_home, detect_os,
    discover_java, discover_launcher, discover_bw_projects,
    find_appnode_config, find_studio_sources, select_source,
)
from .engine_launch import build_launch_config, default_template


class EngineConfigurationError(RuntimeError):
    pass


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="palettekit engine", description="Run a BW app in a headless local engine")
    p.add_argument("--tibco-home", default="", help="TIBCO home (root). Auto-detected if omitted.")
    p.add_argument("--bw-home", default="", help="BW home relative to TIBCO home (e.g. bw/6.x or bw6/6.x/bw/6.x). Auto-detected if omitted.")
    p.add_argument("--workspace", "-w", default="", help="Workspace containing BW application/module projects")
    p.add_argument("--app", action="append", default=[], help="App/module path (repeatable)")
    p.add_argument("--source", choices=["workspace", "studio"], default="workspace")
    p.add_argument("--port", type=int, default=8090)
    p.add_argument("--timeout", type=float, default=5, help="Minutes to wait for ready")
    p.add_argument("--keep", action="store_true")
    p.add_argument("--osgi-command", action="append", default=[])
    p.add_argument("--suite-xml", default="")
    p.add_argument("--report-out", default="")
    p.add_argument("--skip-init-main", action="store_true")
    p.add_argument("--skip-init-non-test", action="store_true")
    p.add_argument("--independent-startup", action="store_true")
    p.add_argument("--custom-args-file", default="")
    p.add_argument("--engine-cmd", default="", help="Override: full engine command to run")
    p.add_argument("--config-dir", default="", help="Config dir (temp if omitted)")
    p.add_argument("--dry-run", action="store_true")
    return p


def _post_suite(port: int, suite_xml: str) -> bytes:
    data = Path(suite_xml).read_bytes()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/bwut/tests/runtest",
        data=data,
        headers={"Content-Type": "application/xml"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv[1:] if argv and argv[0] == "engine" else argv)

    tibco_home = args.tibco_home or auto_detect_tibco_home() or ""
    if not tibco_home:
        eprint("ERROR: could not determine TIBCO_HOME; pass --tibco-home")
        return 2
    tibco_home_p = Path(tibco_home).expanduser().resolve()

    bw_home_rel = auto_detect_bw_home(str(tibco_home_p), args.bw_home or "")
    if not bw_home_rel:
        eprint("ERROR: could not auto-detect BW home; pass --bw-home (e.g. bw/6.x)")
        return 2
    args.tibco_home = str(tibco_home_p)
    args.bw_home = bw_home_rel

    config_dir = Path(args.config_dir).expanduser().resolve() if args.config_dir else Path(tempfile.mkdtemp(prefix="palettekit-engine-"))
    config_dir.mkdir(parents=True, exist_ok=True)

    # Source selection
    source_info = {}
    if args.source == "studio":
        if not args.workspace:
            eprint("ERROR: --source studio requires --workspace")
            return 2
        ws = Path(args.workspace).expanduser().resolve()
        source_info = {k: str(v) for k, v in find_studio_sources(ws).items()}
        # Prefer studio config dir if found
        studio_cfg = find_studio_sources(ws).get("config")
        if studio_cfg and Path(studio_cfg).exists():
            config_dir = Path(studio_cfg).parent
            eprint(f"[palettekit] using studio config: {studio_cfg}")

    # Collect app/module dirs
    module_dirs = list(args.app)
    if args.workspace:
        ws = Path(args.workspace).expanduser().resolve()
        if not module_dirs:
            for p in sorted(ws.iterdir()):
                if p.is_dir() and ((p / "META-INF" / "MANIFEST.MF").exists() or (p / ".project").exists()):
                    module_dirs.append(str(p))
    module_dirs = [str(Path(m).expanduser().resolve()) for m in module_dirs]
    session_projects = [Path(m) for m in module_dirs if Path(m).is_dir()]

    if not (config_dir / "config.ini").exists():
        generate_config(config_dir, tibco_home_p, bw_home_rel, module_dirs, session_projects=session_projects)

    try:
        argv_cmd, meta = build_launch_config(args, config_dir)
    except Exception as ex:
        eprint(f"ERROR: {ex}")
        return 2

    desc = {
        "version": 1,
        "source": args.source,
        "source_info": source_info,
        "tibco_home": str(tibco_home_p),
        "bw_home": bw_home_rel,
        "port": args.port,
        "config_dir": str(config_dir),
        "config_ini": str(config_dir / "config.ini"),
        "dev_properties": str(config_dir / "dev.properties"),
        "launch_argv": argv_cmd,
        "apps": module_dirs,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (config_dir / "engine.json").write_text(json.dumps(desc, indent=2) + "\n", encoding="utf-8")

    if args.dry_run:
        print(json.dumps(desc, indent=2))
        return 0

    eprint(f"[palettekit] starting BW engine (port {args.port})")
    eprint(f"[palettekit] java: {meta.get('java')}")
    eprint(f"[palettekit] launcher: {meta.get('launcher')}")
    proc = subprocess.Popen(argv_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1)
    try:
        ready, impaired = wait_for_ready(proc, args.timeout)
        if not ready:
            eprint("[palettekit] engine did not become ready")
            return 1
        eprint("[palettekit] engine ready" + (" (impaired)" if impaired else ""))

        # Optional OSGi commands (best-effort: requires console socket; not all modes expose it)
        for cmd in (args.osgi_command or []):
            eprint(f"[palettekit] osgi-command requested: {cmd} (best-effort; ignored unless console socket is configured)")

        # Optional BWUT suite run
        if args.suite_xml:
            try:
                report = _post_suite(args.port, args.suite_xml)
                if args.report_out:
                    Path(args.report_out).write_text(report.decode("utf-8", errors="replace"), encoding="utf-8")
                    eprint(f"[palettekit] report written: {args.report_out}")
                else:
                    sys.stdout.write(report.decode("utf-8", errors="replace"))
            except Exception as ex:
                eprint(f"[palettekit] suite execution failed: {ex}")
                if not args.keep:
                    proc.terminate()
                return 1

        if args.keep:
            eprint("[palettekit] --keep set; streaming logs (Ctrl-C to stop)")
            proc.wait()
            return proc.returncode or 0

        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
        return 0
    except KeyboardInterrupt:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        return 130


__all__ = [
    "main", "generate_config", "find_studio_sources", "build_launch_config",
    "default_template", "auto_detect_bw_home", "auto_detect_tibco_home",
    "EngineConfigurationError", "select_source", "discover_bw_projects",
]
