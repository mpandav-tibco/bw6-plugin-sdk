"""Headless BW engine entrypoint (facade).

The implementation is split across engine_discovery/config/control/launch.
This module keeps the stable import surface used by the CLI and tests.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from . import output
from .engine_config import (
    _extend_base_config,
    generate_config,
    stage_app_projects,
)
from .engine_control import (
    fetch_osgi,
    run_osgi_command,
    run_tests_via_rest,
    summarize_applications,
    wait_for_ready_app,
)
from .engine_discovery import (
    auto_detect_bw_home,
    auto_detect_tibco_home,
    discover_bw_projects,
    find_studio_sources,
    select_source,
)
from .engine_launch import build_launch_config, default_template
from .errors import EngineConfigurationError


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="palettekit engine", description="Run a BW app in a headless local engine")
    p.add_argument("--tibco-home", default="", help="TIBCO home (root). Auto-detected if omitted.")
    p.add_argument("--bw-home", default="", help="BW home relative to TIBCO home (e.g. bw/6.x or bw6/6.x/bw/6.x). Auto-detected if omitted.")
    p.add_argument("--workspace", "-w", default="", help="Workspace containing BW application/module projects")
    p.add_argument("--app", action="append", default=[], help="App/module path (repeatable)")
    p.add_argument("--source", choices=["auto", "workspace", "studio"], default="workspace")
    p.add_argument("--port", type=int, default=8090)
    p.add_argument("--timeout", type=float, default=300, help="Seconds to wait for the application to be ready")
    p.add_argument("--keep", action="store_true")
    p.add_argument("--osgi-command", action="append", default=[])
    p.add_argument("--suite-xml", default="")
    p.add_argument("--report-out", default="")
    p.add_argument("--skip-init-main", action="store_true")
    p.add_argument("--skip-init-non-test", action="store_true")
    p.add_argument("--independent-startup", action="store_true")
    p.add_argument("--test-mode", action="store_true",
                   help="run in BW test mode (needed for /bwut; stops process starters from firing; implied by --suite-xml)")
    p.add_argument("--custom-args-file", default="")
    p.add_argument("--engine-cmd", default="", help="Override: full engine command to run")
    p.add_argument("--config-dir", default="", help="Config dir (temp if omitted)")
    p.add_argument("--keep-config", action="store_true", help="Keep the generated config dir/logs")
    p.add_argument("--dry-run", action="store_true")
    return p


def _spawn_engine(argv: list[str], keep: bool = False) -> subprocess.Popen:
    """Start the engine process.

    The launcher runs Equinox with ``-console`` (gosh). gosh reads stdin and
    stops its shell on EOF, which ends the engine when this process has no
    interactive stdin (CI, IDE terminals, ``subprocess``). Hand it an open
    pipe that is never written to so the shell blocks instead of exiting.

    With ``--keep`` the engine must outlive this process, and a pipe closes
    when we exit; on an interactive terminal inherit its stdin instead.
    """
    stdin = None if keep and sys.stdin is not None and sys.stdin.isatty() else subprocess.PIPE
    return subprocess.Popen(argv, stdin=stdin, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)


def _stop_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if proc.stdin is not None:
        with contextlib.suppress(OSError):
            proc.stdin.close()
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def _print_application_states(port: int) -> None:
    """Explain a start that timed out by asking the still-running engine."""
    console = fetch_osgi(port, "la")
    if console is None:
        output.err("[palettekit] the engine console is not reachable; it may have exited")
        return
    states = summarize_applications(console)
    if not states:
        output.err("[palettekit] the engine reports no deployed applications")
        return
    output.err("[palettekit] application state reported by the engine:")
    for line in states:
        output.err(f"  {line}")
    if any("Deploying" in line or "Resolved" in line for line in states):
        output.err("[palettekit] the application was deployed but never started. If a stock BW "
               "application that uses no custom palette stalls the same way, suspect the BW "
               "installation (a fresh install fixed it before). Otherwise retry with "
               "--studio-launch (see docs/support-matrix.md, 'Headless engine on Windows').")


def _print_failure_tail(config_dir: Path, lines: int = 40) -> None:
    log = config_dir / "engine.log"
    if not log.is_file():
        return
    tail = log.read_text(errors="ignore").splitlines()[-lines:]
    if not tail:
        return
    output.err(f"[palettekit] --- last {len(tail)} engine log lines ({log}) ---")
    for line in tail:
        output.err(line)
    output.err("[palettekit] --- end engine log ---")


@dataclass(frozen=True)
class _Homes:
    tibco_home: Path
    bw_home: str


@dataclass(frozen=True)
class _SourceSelection:
    workspace: Path | None
    source_info: dict[str, str]
    use_studio: bool


def _parse_engine_args(argv: list[str] | None) -> argparse.Namespace:
    parser = _build_parser()
    return parser.parse_args(argv[1:] if argv and argv[0] == "engine" else argv)


def _resolve_homes(args: argparse.Namespace) -> _Homes | int:
    tibco_home = args.tibco_home or auto_detect_tibco_home() or ""
    if not tibco_home:
        output.err("ERROR: could not determine TIBCO_HOME; pass --tibco-home")
        return 2
    tibco_home_p = Path(tibco_home).expanduser().resolve()
    bw_home_rel = auto_detect_bw_home(str(tibco_home_p), args.bw_home or "")
    if not bw_home_rel:
        output.err("ERROR: could not auto-detect BW home; pass --bw-home (e.g. bw/6.x)")
        return 2
    args.tibco_home = str(tibco_home_p)
    args.bw_home = bw_home_rel
    return _Homes(tibco_home=tibco_home_p, bw_home=bw_home_rel)


def _prepare_config_dir(args: argparse.Namespace) -> tuple[bool, Path]:
    auto_config_dir = not args.config_dir
    config_dir = Path(args.config_dir).expanduser().resolve() if args.config_dir else Path(tempfile.mkdtemp(prefix="palettekit-engine-"))
    config_dir.mkdir(parents=True, exist_ok=True)
    return auto_config_dir, config_dir


def _lookup_studio_source(args: argparse.Namespace,
                          ws: Path | None) -> tuple[dict[str, str], bool] | int:
    """Return ``(source_info, use_studio)`` for studio/auto modes, or an exit code."""
    if args.source == "studio":
        if not ws:
            output.err("ERROR: --source studio requires --workspace")
            return 2
        info = {k: str(v) for k, v in find_studio_sources(ws).items() if v}
        return info, True
    if args.source == "auto" and ws:
        found = find_studio_sources(ws)
        if found.get("config"):
            return {k: str(v) for k, v in found.items() if v}, True
    return {}, False


def _select_engine_source(args: argparse.Namespace) -> _SourceSelection | int:
    ws = Path(args.workspace).expanduser().resolve() if args.workspace else None
    lookup = _lookup_studio_source(args, ws)
    if isinstance(lookup, int):
        return lookup
    source_info, use_studio = lookup
    if not use_studio:
        return _SourceSelection(workspace=ws, source_info=source_info, use_studio=False)
    if not source_info.get("config"):
        output.err(f"ERROR: no Studio launch config found under {ws} "
               "(expected .metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini)")
        return 2
    output.err(f"[palettekit] using studio config: {source_info['config']}")
    return _SourceSelection(workspace=ws, source_info=source_info, use_studio=True)


def _resolve_app_entries(args: argparse.Namespace, ws: Path | None) -> list[str]:
    # Accept project names relative to --workspace too.
    module_dirs = []
    for entry in args.app:
        candidate = Path(entry).expanduser()
        if not candidate.exists() and ws is not None and (ws / entry).exists():
            candidate = ws / entry
        module_dirs.append(str(candidate.resolve()))
    return module_dirs


def _discover_workspace_projects(ws: Path) -> list[str]:
    found = []
    for p in sorted(ws.iterdir()):
        if p.is_dir() and ((p / "META-INF" / "MANIFEST.MF").exists() or (p / ".project").exists()):
            found.append(str(p))
    return found


def _collect_module_dirs(args: argparse.Namespace, ws: Path | None) -> list[str]:
    module_dirs = _resolve_app_entries(args, ws)
    if ws and not module_dirs:
        module_dirs = _discover_workspace_projects(ws)
    return module_dirs


def _stage_projects(module_dirs: list[str], config_dir: Path) -> tuple[list[Path], list[Path]]:
    session_projects = [Path(m) for m in module_dirs if Path(m).is_dir()]
    if not session_projects:
        return session_projects, []
    # Stage application projects so headless BPEL init gets the WSDL/core-model
    # wiring it needs (a bare Equinox runtime does not have Studio's EMF setup).
    staged_projects = stage_app_projects(session_projects, config_dir / "apps")
    return session_projects, staged_projects


def _generate_engine_config(selection: _SourceSelection, config_dir: Path, homes: _Homes,
                            session_projects: list[Path], staged_projects: list[Path]) -> None:
    if selection.use_studio:
        _extend_base_config(Path(selection.source_info["config"]), config_dir, staged_projects,
                            homes.tibco_home, homes.bw_home, workspace=selection.workspace)
    else:
        projects = staged_projects or session_projects
        generate_config(config_dir, homes.tibco_home, homes.bw_home, [str(p) for p in projects],
                        session_projects=projects)


def _build_launch_config_or_error(args: argparse.Namespace,
                                  config_dir: Path) -> tuple[list[str], dict] | int:
    try:
        return build_launch_config(args, config_dir)
    except Exception as ex:  # noqa: BLE001 - engine command boundary: report launch-config failures as exit 2
        output.err(f"ERROR: {type(ex).__name__}: {ex}")
        return 2


def _write_engine_description(args: argparse.Namespace, selection: _SourceSelection, homes: _Homes,
                              config_dir: Path, module_dirs: list[str],
                              argv_cmd: list[str]) -> dict:
    desc = {
        "version": 1,
        "source": args.source,
        "source_info": selection.source_info,
        "tibco_home": str(homes.tibco_home),
        "bw_home": homes.bw_home,
        "port": args.port,
        "config_dir": str(config_dir),
        "config_ini": str(config_dir / "config.ini"),
        "dev_properties": str(config_dir / "dev.properties"),
        "launch_argv": argv_cmd,
        "apps": module_dirs,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (config_dir / "engine.json").write_text(json.dumps(desc, indent=2) + "\n", encoding="utf-8")
    return desc


def _announce_launch(args: argparse.Namespace, config_dir: Path, meta: dict) -> None:
    output.err(f"[palettekit] starting BW engine (port {args.port})")
    output.err(f"[palettekit] java: {meta.get('java')}")
    output.err(f"[palettekit] launcher: {meta.get('launcher')}")
    output.err(f"[palettekit] engine log: {config_dir / 'engine.log'}")


def _report_not_ready(args: argparse.Namespace, config_dir: Path, ready_line: str) -> None:
    output.err("[palettekit] engine did not become ready")
    if ready_line:
        output.err(f"[palettekit] last ready line: {ready_line}")
    _print_application_states(args.port)
    _print_failure_tail(config_dir)


def _run_osgi_commands(args: argparse.Namespace) -> None:
    for cmd in (args.osgi_command or []):
        output.err(f"[palettekit] osgi: {cmd}")
        run_osgi_command(args.port, cmd)


def _emit_suite_report(args: argparse.Namespace, report: str) -> None:
    if args.report_out:
        Path(args.report_out).expanduser().write_text(report, encoding="utf-8")
        output.err(f"[palettekit] report written: {args.report_out}")
    else:
        sys.stdout.write(report)
        if not report.endswith("\n"):
            sys.stdout.write("\n")


def _run_suite(args: argparse.Namespace, config_dir: Path) -> int | None:
    test_rc, report = run_tests_via_rest(args.port, args.suite_xml)
    if report:
        _emit_suite_report(args, report)
    if test_rc != 0:
        _print_failure_tail(config_dir)
        return 2
    return None


def _run_engine_session(args: argparse.Namespace, config_dir: Path,
                        proc: subprocess.Popen, app_names: list[str]) -> int:
    ready, impaired, ready_line, impaired_line = wait_for_ready_app(
        proc, args.timeout, app_names, log_path=config_dir / "engine.log")
    if impaired:
        output.err(f"[palettekit] IMPAIRED: {impaired_line}")
    if not ready:
        _report_not_ready(args, config_dir, ready_line)
        return 1
    output.err(f"[palettekit] engine ready: {ready_line}")
    _run_osgi_commands(args)
    if args.suite_xml:
        suite_rc = _run_suite(args, config_dir)
        if suite_rc is not None:
            return suite_rc
    if args.keep:
        output.err(f"[palettekit] --keep set; engine left running (pid {proc.pid}, "
               f"http://localhost:{args.port}); press Ctrl-C to stop")
        proc.wait()
        return 0
    return 0


def _cleanup_engine(args: argparse.Namespace, config_dir: Path, auto_config_dir: bool,
                    proc: subprocess.Popen, interrupted: bool) -> None:
    if not args.keep or interrupted:
        _stop_process(proc)
    if auto_config_dir and not args.keep_config and not args.keep:
        import shutil
        shutil.rmtree(config_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    args = _parse_engine_args(argv)
    homes = _resolve_homes(args)
    if isinstance(homes, int):
        return homes
    auto_config_dir, config_dir = _prepare_config_dir(args)

    selection = _select_engine_source(args)
    if isinstance(selection, int):
        return selection

    module_dirs = _collect_module_dirs(args, selection.workspace)
    session_projects, staged_projects = _stage_projects(module_dirs, config_dir)
    _generate_engine_config(selection, config_dir, homes, session_projects, staged_projects)

    launch = _build_launch_config_or_error(args, config_dir)
    if isinstance(launch, int):
        return launch
    argv_cmd, meta = launch
    desc = _write_engine_description(args, selection, homes, config_dir, module_dirs, argv_cmd)

    if args.dry_run:
        output.plain(json.dumps(desc, indent=2))
        return 0

    _announce_launch(args, config_dir, meta)
    proc = _spawn_engine(argv_cmd, keep=bool(args.keep))
    app_names = [Path(m).name for m in module_dirs]
    interrupted = False
    try:
        return _run_engine_session(args, config_dir, proc, app_names)
    except KeyboardInterrupt:
        interrupted = True
        output.err("\n[palettekit] stopping engine")
        return 130
    finally:
        _cleanup_engine(args, config_dir, auto_config_dir, proc, interrupted)


__all__ = [
    "main", "generate_config", "find_studio_sources", "build_launch_config",
    "default_template", "auto_detect_bw_home", "auto_detect_tibco_home",
    "EngineConfigurationError", "select_source", "discover_bw_projects",
]
