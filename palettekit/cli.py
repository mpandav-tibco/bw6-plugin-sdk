from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from . import build as buildmod
from . import doctor as doctormod
from . import engine as engine_module
from . import output
from .bwinstall import bw_dir
from .descriptor import Descriptor, load, resource_picker_warnings
from .errors import PaletteKitError
from .generator import render, warn_orphan_logic
from .plan import format_plan
from .scaffold import init as scaffold_init


def _bw_home(value: str | None) -> Path:
    if value:
        return Path(value).expanduser()
    env = os.environ.get("BW_HOME")
    if env:
        return Path(env).expanduser()
    raise SystemExit("pass --bw-home (or set BW_HOME) to the BW6 installation")


def _fingerprint(descriptor, root: Path):
    entries = [(descriptor.source, descriptor.source.stat().st_mtime_ns)]
    # The author's own activity classes live next to the descriptor.
    logic = descriptor.source.parent / "logic"
    if logic.is_dir():
        for path in logic.rglob("*.java"):
            st = path.stat()
            entries.append((path, st.st_mtime_ns ^ st.st_size))
    base = root / "palettekit"
    if base.exists():
        for path in base.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if path.suffix in {".py", ".java", ".xml", ".MF", ".properties", ".xsd", ".ecore", ".genmodel",
                               ".product", ".target", ".ini", ".md", ".yaml", ".yml", ".project", ".classpath"}:
                st = path.stat()
                entries.append((path, st.st_mtime_ns ^ st.st_size))
    return tuple(sorted((str(p), v) for p, v in entries))


def _with_created(before, after):
    """``before`` plus files the build itself created (such as new logic/ stubs).

    Edits made while the build ran still differ from ``before`` and trigger
    another cycle; only brand-new files are absorbed.
    """
    known = {path for path, _ in before}
    return tuple(sorted(set(before) | {entry for entry in after if entry[0] not in known}))


def _dev_loop(descriptor, bw_home: Path, out: Path, interval: float, once: bool,
              emf_codegen: bool = True, jobs: int = 2) -> None:
    root = Path(__file__).resolve().parent.parent
    last = None
    output.info("dev mode - watching descriptor and templates (Ctrl+C to stop)")
    try:
        while True:
            current = _fingerprint(descriptor, root)
            if current != last:
                try:
                    buildmod.build(descriptor, bw_home, out, emf_codegen=emf_codegen, jobs=jobs)
                    buildmod.install(descriptor, bw_home, out)
                    last = _with_created(current, _fingerprint(descriptor, root))
                    output.info("dev cycle complete")
                except Exception as e:  # noqa: BLE001 - dev watch loop boundary: log the failed cycle and keep watching
                    output.err(f"[palettekit] dev cycle failed: {type(e).__name__}: {e}")
                    # Keep watching; next change or retry will pick up.
                    last = current
            if once:
                return
            time.sleep(interval)
    except KeyboardInterrupt:
        output.plain("\n[palettekit] dev mode stopped")


def _add_common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("-d", "--descriptor", default="palette.yaml", help="path to palette.yaml")
    p.add_argument("-o", "--out", default="build", help="output directory")


def _add_generate_parser(sub: argparse._SubParsersAction) -> None:
    p_gen = sub.add_parser("generate", help="render the Eclipse projects only")
    _add_common_args(p_gen)
    p_gen.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")


def _add_plan_parser(sub: argparse._SubParsersAction) -> None:
    p_plan = sub.add_parser("plan", help="show what the descriptor would generate")
    _add_common_args(p_plan)
    p_plan.add_argument("--json", action="store_true", help="emit machine-readable JSON")


def _add_validate_parser(sub: argparse._SubParsersAction) -> None:
    p_validate = sub.add_parser("validate", help="validate a descriptor without generating")
    p_validate.add_argument("-d", "--descriptor", default="palette.yaml", help="path to palette.yaml")
    p_validate.add_argument("--json", action="store_true", help="emit machine-readable JSON")


def _add_ui_parser(sub: argparse._SubParsersAction) -> None:
    p_ui = sub.add_parser("ui", help="open the local descriptor designer")
    p_ui.add_argument("-d", "--descriptor", default="palette.yaml", help="path to palette.yaml")
    p_ui.add_argument("--host", default="127.0.0.1",
                      help="bind address (default: 127.0.0.1)")
    p_ui.add_argument("--port", type=int, default=8765,
                      help="HTTP port (default: 8765)")
    p_ui.add_argument("--no-browser", action="store_true", help="do not open a browser window")


def _add_mcp_parser(sub: argparse._SubParsersAction) -> None:
    p_mcp = sub.add_parser("mcp", help="run the MCP server for AI clients (stdio)")
    p_mcp.add_argument("-d", "--descriptor", default="palette.yaml", help="path to palette.yaml")
    p_mcp.add_argument("--root",
                       help="sandbox root for path tools (default: the descriptor's parent)")


def _add_build_parser(sub: argparse._SubParsersAction) -> None:
    p_build = sub.add_parser("build", help="generate, compile, jar and publish a p2 repo")
    _add_common_args(p_build)
    p_build.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_build.add_argument("--no-install", action="store_true",
                         help="stop after assembling build/dist/; do not install into BW6/Studio")
    p_build.add_argument("--no-docs", action="store_true",
                         help="skip writing the HTML user guide into the palette")
    p_build.add_argument("--no-emf-codegen", action="store_true",
                         help="reuse the template model classes instead of regenerating them")
    p_build.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 2),
                         help="number of parallel model generation jobs")


def _add_install_parser(sub: argparse._SubParsersAction) -> None:
    p_install = sub.add_parser("install", help="install the palette into BW6/Studio")
    _add_common_args(p_install)
    p_install.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_install.add_argument("--no-studio", action="store_true", help="skip p2 installation into Studio")
    p_install.add_argument("--package",
                           help="install from a package zip created by 'palettekit package'")


def _add_package_parser(sub: argparse._SubParsersAction) -> None:
    p_package = sub.add_parser(
        "package", help="create a single-file distribution package from a finished build")
    _add_common_args(p_package)
    p_package.add_argument("--no-docs", action="store_true",
                           help="exclude doc/ from the package")


def _add_engine_parser(sub: argparse._SubParsersAction) -> None:
    p_engine = sub.add_parser("engine", help="run a BW application in a headless local engine")
    p_engine.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_engine.add_argument("-w", "--workspace",
                          help="Studio workspace containing .com.tibco.bw.rad/runtime.target")
    p_engine.add_argument("--app", action="append", default=[],
                          help="BW project directory (repeatable)")
    p_engine.add_argument("--studio-launch", action="store_true",
                          help="reuse the launch configuration Studio generated for this workspace")
    p_engine.add_argument("--port", type=int, default=8090,
                          help="HTTP port (default: 8090)")
    p_engine.add_argument("--timeout", type=int, default=300,
                          help="seconds to wait for the application to be ready (default: 300)")
    p_engine.add_argument("--osgi-command", action="append", default=[],
                          help="OSGi command to run after startup (repeatable)")
    p_engine.add_argument("--suite-xml", help="BW test suite XML posted to /bwut/tests/runtest")
    p_engine.add_argument("--report-out", help="write the test report to this file")
    p_engine.add_argument("--keep", action="store_true", help="leave the engine running")
    p_engine.add_argument("--config-dir",
                          help="write the generated OSGi config/logs here (default: a temp dir)")
    p_engine.add_argument("--test-mode", action="store_true",
                          help="run in BW test mode, needed for /bwut; process starters do not "
                               "fire in this mode (implied by --suite-xml)")
    p_engine.add_argument("--custom-args-file",
                          help="extra JVM/engine arguments file (one per line)")
    p_engine.add_argument("--keep-config", action="store_true",
                          help="keep the generated OSGi config dir/logs")


def _add_test_parser(sub: argparse._SubParsersAction) -> None:
    p_test = sub.add_parser("test", help="run the descriptor's demo BW application through the engine")
    _add_common_args(p_test)
    p_test.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_test.add_argument("--unit", action="store_true",
                        help="run the generated per-activity JUnit 5 logic tests "
                             "(logic/test) without starting the BW engine")
    p_test.add_argument("--workspace", "-w",
                        help="Studio workspace with a BWApplication launch configuration")
    p_test.add_argument("--port", type=int, default=8090,
                        help="HTTP port (default: 8090)")
    p_test.add_argument("--timeout", type=int, default=300,
                        help="seconds to wait for the application to be ready")
    p_test.add_argument("--suite-xml", help="use this suite XML instead of generating one")
    p_test.add_argument("--report-out", help="write the engine test report here")
    p_test.add_argument("--dry-run", action="store_true",
                        help="prepare the suite and print the command without starting the engine")
    p_test.add_argument("--generate-demo", action="store_true",
                        help="create the demo BW application with BW's headless designer (bwdesign)")
    p_test.add_argument("--demo-dir",
                        help="demo BW application directory: read from here, or with "
                             "--generate-demo write the generated projects here "
                             "(default: demo.appDir when testing, <out>/demo-bwapp when generating)")
    p_test.add_argument("--force", action="store_true",
                        help="with --generate-demo, replace an existing demo application directory")
    p_test.add_argument("--demo-export", action="store_true",
                        help="validate and export the generated application as an EAR")
    p_test.add_argument("--bwdesign-timeout", type=int, default=900,
                        help="seconds to wait for bwdesign (default 900)")


def _add_dev_parser(sub: argparse._SubParsersAction) -> None:
    p_dev = sub.add_parser("dev", help="rebuild and reinstall the palette when files change")
    _add_common_args(p_dev)
    p_dev.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_dev.add_argument("--interval", type=float, default=2.0,
                       help="seconds between rebuild checks (default: 2.0)")
    p_dev.add_argument("--once", action="store_true", help="run one build/install cycle and exit")
    p_dev.add_argument("--no-emf-codegen", action="store_true",
                       help="reuse the template model classes instead of regenerating them")
    p_dev.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 2),
                       help="number of parallel model generation jobs")


def _add_uninstall_parser(sub: argparse._SubParsersAction) -> None:
    p_uninstall = sub.add_parser("uninstall", help="remove the palette from BW6/Studio")
    _add_common_args(p_uninstall)
    p_uninstall.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_uninstall.add_argument("--no-studio", action="store_true", help="skip p2 removal from Studio")
    p_uninstall.add_argument("--purge", action="store_true", help="also delete the palette files")


def _add_repair_parser(sub: argparse._SubParsersAction) -> None:
    p_repair = sub.add_parser("repair", help="inspect/repair palette installation state (files/link/p2)")
    _add_common_args(p_repair)
    p_repair.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_repair.add_argument("--no-studio", action="store_true", help="skip Studio p2 repair")
    p_repair.add_argument("--json", action="store_true", help="emit machine-readable JSON")


def _add_init_parser(sub: argparse._SubParsersAction) -> None:
    p_init = sub.add_parser("init", help="create a starter palette descriptor")
    p_init.add_argument("directory", help="target directory for the new palette")
    p_init.add_argument("--name", default="MyTools",
                        help="palette name (default: MyTools)")
    p_init.add_argument("--package", default="com.example.bw.mytools",
                        help="Java package and bundle prefix (default: com.example.bw.mytools)")


def _add_doctor_parser(sub: argparse._SubParsersAction) -> None:
    p_doctor = sub.add_parser("doctor", help="check the BusinessWorks installation")
    p_doctor.add_argument("--bw-home", help="TIBCO/BW installation home (default: auto-detected)")
    p_doctor.add_argument("--json", action="store_true", help="emit machine-readable JSON")


def _add_clean_parser(sub: argparse._SubParsersAction) -> None:
    p_clean = sub.add_parser("clean", help="remove build output")
    p_clean.add_argument("-o", "--out", default="build",
                         help="output directory to remove (default: build)")


def _add_reference_parser(sub: argparse._SubParsersAction) -> None:
    sub.add_parser("reference", help="print the CLI reference as Markdown")


def _add_docs_parser(sub: argparse._SubParsersAction) -> None:
    p_docs = sub.add_parser("docs", help="render the HTML user guide for a palette")
    p_docs.add_argument("-d", "--descriptor", default="palette.yaml", help="path to palette.yaml")
    p_docs.add_argument("-o", "--out", default=str(Path("build") / "doc"),
                        help="output directory for the guide")


def _add_schema_parser(sub: argparse._SubParsersAction) -> None:
    p_schema = sub.add_parser("schema", help="print the descriptor JSON Schema")
    p_schema.add_argument("-o", "--out", help="write the schema to this file instead of stdout")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="palettekit",
        description="Descriptor-driven BusinessWorks 6 extension SDK",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    _add_generate_parser(sub)
    _add_plan_parser(sub)
    _add_validate_parser(sub)
    _add_ui_parser(sub)
    _add_mcp_parser(sub)
    _add_build_parser(sub)
    _add_install_parser(sub)
    _add_package_parser(sub)
    _add_engine_parser(sub)
    _add_test_parser(sub)
    _add_dev_parser(sub)
    _add_uninstall_parser(sub)
    _add_repair_parser(sub)
    _add_init_parser(sub)
    _add_doctor_parser(sub)
    _add_clean_parser(sub)
    _add_reference_parser(sub)
    _add_schema_parser(sub)
    _add_docs_parser(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; failures the user can act on print one line instead of a traceback."""
    try:
        return _main(argv)
    except PaletteKitError as exc:
        output.err(f"[palettekit] ERROR: {exc}")
        return 1
    except subprocess.CalledProcessError as exc:
        command = exc.cmd[0] if isinstance(exc.cmd, (list, tuple)) and exc.cmd else exc.cmd
        output.err(f"[palettekit] ERROR: {command} exited with status {exc.returncode}; "
                   "its output is above")
        return 1


def _out_path(args: argparse.Namespace) -> Path:
    return Path(getattr(args, "out", "build")).expanduser()


def _load_descriptor(args: argparse.Namespace) -> Descriptor:
    return load(args.descriptor)


def _cmd_reference(args: argparse.Namespace) -> int:
    from .cliref import render as render_ref
    output.plain(render_ref(build_parser()))
    return 0


def _cmd_schema(args: argparse.Namespace) -> int:
    from .descriptor_schema import schema_json
    text = schema_json()
    if args.out:
        Path(args.out).expanduser().write_text(text, encoding="utf-8")
        output.info(f"wrote {args.out}")
    else:
        output.plain(text, end="")
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    path = scaffold_init(Path(args.directory).expanduser(), args.name, args.package)
    output.info(f"created {path}")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    passed, failed = doctormod.run(_bw_home(args.bw_home))
    if getattr(args, "json", False):
        output.plain(json.dumps({
            "ok": len(failed) == 0,
            "passed": [{"name": c.name, "detail": c.detail} for c in passed],
            "failed": [{"name": c.name, "detail": c.detail} for c in failed],
        }, indent=2))
    else:
        for check in passed:
            output.plain(f"  OK   {check.name}" + (f"  ({check.detail})" if check.detail else ""))
        for check in failed:
            output.plain(f"  FAIL {check.name}" + (f"  ({check.detail})" if check.detail else ""))
        output.plain(f"\n{len(passed)} passed, {len(failed)} failed")
    return 1 if failed else 0


def _expand_path_str(value: str | None) -> str:
    return str(Path(value).expanduser()) if value else ""


def _engine_argv(args: argparse.Namespace, bw_home: Path, bw_rel: str) -> list[str]:
    argv = ["engine", "--tibco-home", str(bw_home),
            "--bw-home", bw_rel,
            "--port", str(args.port), "--timeout", str(args.timeout)]

    def append_if(condition: bool, extra: list[str]) -> None:
        if condition:
            argv.extend(extra)

    append_if(bool(args.workspace), ["--workspace", _expand_path_str(args.workspace)])
    append_if(bool(args.studio_launch), ["--source", "studio"])
    for app in args.app:
        argv += ["--app", app]
    for command in args.osgi_command:
        argv += ["--osgi-command", command]
    append_if(bool(args.suite_xml), ["--suite-xml", args.suite_xml])
    append_if(bool(args.test_mode), ["--test-mode"])
    append_if(bool(args.report_out), ["--report-out", args.report_out])
    append_if(bool(args.keep), ["--keep"])
    append_if(bool(args.config_dir), ["--config-dir", args.config_dir])
    append_if(bool(args.custom_args_file), ["--custom-args-file", args.custom_args_file])
    append_if(bool(args.keep_config), ["--keep-config"])
    return argv


def _cmd_engine(args: argparse.Namespace) -> int:
    bw_home = _bw_home(args.bw_home)
    bw = bw_dir(bw_home)
    try:
        bw_rel = str(bw.relative_to(bw_home))
    except ValueError:
        bw_rel = str(bw)
    return engine_module.main(_engine_argv(args, bw_home, bw_rel))


def _cmd_test(args: argparse.Namespace) -> int:
    if getattr(args, "unit", False):
        from .unit_test import run_unit_tests
        return run_unit_tests(
            descriptor=Path(args.descriptor).expanduser(),
            bw_home=_bw_home(args.bw_home) if args.bw_home or os.environ.get("BW_HOME") else None,
            out=Path(args.out).expanduser(),
        )
    from . import engine_test
    return engine_test.run_test_command(
        descriptor=Path(args.descriptor).expanduser(),
        out=Path(args.out).expanduser(),
        bw_home=_bw_home(args.bw_home) if args.bw_home or os.environ.get("BW_HOME") else None,
        workspace=Path(args.workspace).expanduser() if args.workspace else None,
        port=args.port,
        timeout=args.timeout,
        suite_xml=Path(args.suite_xml).expanduser() if args.suite_xml else None,
        report_out=Path(args.report_out).expanduser() if args.report_out else None,
        dry_run=args.dry_run,
        generate_demo=args.generate_demo,
        demo_dir=Path(args.demo_dir).expanduser() if args.demo_dir else None,
        demo_export=args.demo_export,
        bwdesign_timeout=args.bwdesign_timeout,
        force=args.force,
    )


def _cmd_clean(args: argparse.Namespace) -> int:
    out = _out_path(args)
    if out.exists():
        shutil.rmtree(out)
    return 0


def _validate_load_error(args: argparse.Namespace, exc: Exception) -> int:
    if getattr(args, "json", False):
        output.plain(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, indent=2))
    else:
        output.info(f"INVALID: {type(exc).__name__}: {exc}")
    return 1


def _validate_schema_errors(args: argparse.Namespace, schema_errors: list[str]) -> int:
    if getattr(args, "json", False):
        output.plain(json.dumps({"ok": False, "errors": schema_errors}, indent=2))
    else:
        output.info("INVALID (schema):")
        for error in schema_errors:
            output.plain(f"  - {error}")
    return 1


def _inheritance_counts(descriptor: Descriptor) -> tuple[int, int]:
    activities = getattr(descriptor, "activities_from_inheritance", None)
    if activities is None:
        activities = sum(1 for a in descriptor.activities if getattr(a, "extends", None))
    shared = getattr(descriptor, "shared_resources_from_inheritance", None)
    if shared is None:
        shared = sum(1 for s in descriptor.shared_resources if getattr(s, "extends", None))
    return int(activities), int(shared)


def _validate_success(args: argparse.Namespace, descriptor: Descriptor,
                      warnings: list[str]) -> int:
    activities_from, shared_from = _inheritance_counts(descriptor)
    result = {
        "ok": True,
        "descriptor": str(Path(args.descriptor).expanduser()),
        "palette": descriptor.palette.name,
        "version": descriptor.palette.version,
        "activities": [a.name for a in descriptor.activities],
        "sharedResources": [s.name for s in descriptor.shared_resources],
        "activitiesFromInheritance": activities_from,
        "sharedResourcesFromInheritance": shared_from,
        "warnings": warnings,
    }
    if getattr(args, "json", False):
        output.plain(json.dumps(result, indent=2))
    else:
        line = (f"[palettekit] VALID: {descriptor.palette.name} {descriptor.palette.version} "
                f"({len(descriptor.activities)} activities, "
                f"{len(descriptor.shared_resources)} shared resources)")
        if activities_from or shared_from:
            line += (f" ({activities_from} activities, {shared_from} shared resources "
                     "from inheritance)")
        output.plain(line)
        for warning in warnings:
            output.plain(f"  warning: {warning}")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        descriptor = load(args.descriptor)
    except Exception as e:  # noqa: BLE001 - validate command boundary: any descriptor load failure is INVALID
        return _validate_load_error(args, e)
    import yaml as _yaml

    from .descriptor_schema import semantic_errors, unknown_keys
    raw_descriptor = _yaml.safe_load(
        Path(args.descriptor).expanduser().read_text(encoding="utf-8")) or {}
    schema_errors = semantic_errors(raw_descriptor)
    warnings = unknown_keys(raw_descriptor) + resource_picker_warnings(descriptor)
    if schema_errors:
        return _validate_schema_errors(args, schema_errors)
    return _validate_success(args, descriptor, warnings)


def _cmd_ui(args: argparse.Namespace) -> int:
    from .ui.server import serve
    serve(args.descriptor, host=args.host, port=args.port,
          open_browser=not args.no_browser)
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp_server import serve as serve_mcp
    serve_mcp(args.descriptor, args.root)
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    descriptor = _load_descriptor(args)
    out = _out_path(args)
    if len(descriptor.activities) > 1:
        from .sdk_generator import generate as generate_sdk
        generate_sdk(descriptor, out / "workspace", out / ".work" / "staging")
    else:
        render(descriptor, out / "workspace")
    if descriptor.shared_resources:
        from .sharedresource_generator import generate_shared_resources
        generated = generate_shared_resources(descriptor, out / "workspace")
        output.info(f"generated {len(descriptor.shared_resources)} shared resource(s) ({len(generated)} projects)")
    from .help_bundle import generate_help_bundle
    help_project = generate_help_bundle(descriptor, out / "workspace")
    output.info(f"generated Studio help bundle {help_project.name}")
    warn_orphan_logic(descriptor)
    output.info(f"projects rendered at {out / 'workspace'}")
    return 0


def _plan_activity_json(activity) -> dict:
    entry = {"name": activity.name, "kind": activity.kind, "resource": activity.resource,
             "properties": [p.name for p in activity.properties],
             "customTabs": [{"name": t.name, "label": t.label}
                            for t in getattr(activity, "custom_tabs", []) or []]}
    if getattr(activity, "extends", None):
        entry["extends"] = activity.extends
    return entry


def _plan_shared_resource_json(resource) -> dict:
    entry = {"name": resource.name, "displayName": resource.display_name,
             "fields": [f.name for f in resource.fields]}
    if getattr(resource, "extends", None):
        entry["extends"] = resource.extends
    return entry


def _cmd_plan(args: argparse.Namespace) -> int:
    descriptor = _load_descriptor(args)
    if getattr(args, "json", False):
        output.plain(json.dumps({
            "palette": {"name": descriptor.palette.name, "displayName": descriptor.palette.display_name, "package": descriptor.palette.package, "namespace": descriptor.palette.namespace, "version": descriptor.palette.version, "provider": descriptor.palette.provider},
            "activities": [_plan_activity_json(a) for a in descriptor.activities],
            "sharedResources": [_plan_shared_resource_json(s) for s in descriptor.shared_resources],
        }, indent=2))
    else:
        output.plain(format_plan(descriptor))
    return 0


def _cmd_docs(args: argparse.Namespace) -> int:
    from .docgen import generate_docs
    try:
        descriptor = _load_descriptor(args)
    except (OSError, ValueError) as exc:
        output.err(f"[palettekit] ERROR: could not load descriptor {args.descriptor}: {exc}")
        return 1
    out = Path(args.out).expanduser()
    written = generate_docs(descriptor, out)
    output.info(f"wrote {len(written)} documentation file(s) to {out}")
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    descriptor = _load_descriptor(args)
    out = _out_path(args)
    bw_home = _bw_home(args.bw_home)
    buildmod.build(descriptor, bw_home, out, emf_codegen=not args.no_emf_codegen,
                   jobs=args.jobs, include_docs=not args.no_docs)
    if not args.no_install:
        buildmod.install(descriptor, bw_home, out)
    return 0


def _cmd_install(args: argparse.Namespace) -> int:
    if getattr(args, "package", None):
        from .install import install_package

        descriptor = None
        if Path(args.descriptor).expanduser().is_file():
            descriptor = _load_descriptor(args)
        install_package(descriptor, _bw_home(args.bw_home),
                        Path(args.package).expanduser(),
                        studio=not args.no_studio)
        return 0
    descriptor = _load_descriptor(args)
    out = _out_path(args)
    bw_home = _bw_home(args.bw_home)
    buildmod.install(descriptor, bw_home, out, studio=not args.no_studio)
    return 0


def _cmd_package(args: argparse.Namespace) -> int:
    from .packaging import create_package

    descriptor = _load_descriptor(args)
    create_package(descriptor, _out_path(args), include_docs=not args.no_docs)
    return 0


def _cmd_dev(args: argparse.Namespace) -> int:
    descriptor = _load_descriptor(args)
    out = _out_path(args)
    bw_home = _bw_home(args.bw_home)
    _dev_loop(descriptor, bw_home, out, args.interval, args.once,
              emf_codegen=not args.no_emf_codegen, jobs=args.jobs)
    return 0


def _cmd_uninstall(args: argparse.Namespace) -> int:
    descriptor = _load_descriptor(args)
    out = _out_path(args)
    bw_home = _bw_home(args.bw_home)
    buildmod.uninstall(descriptor, bw_home, out, studio=not args.no_studio, purge=args.purge)
    return 0


def _cmd_repair(args: argparse.Namespace) -> int:
    descriptor = _load_descriptor(args)
    out = _out_path(args)
    bw_home = _bw_home(args.bw_home)
    result = buildmod.repair(descriptor, bw_home, out, studio=not args.no_studio)
    if getattr(args, "json", False):
        output.plain(json.dumps(result, indent=2))
    if result.get("status") != "ok":
        output.info(f"repair hint: {result.get('hint', 'see install-report.json')}")
        return 2
    return 0


_COMMAND_HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "generate": _cmd_generate,
    "plan": _cmd_plan,
    "validate": _cmd_validate,
    "ui": _cmd_ui,
    "mcp": _cmd_mcp,
    "build": _cmd_build,
    "install": _cmd_install,
    "package": _cmd_package,
    "engine": _cmd_engine,
    "test": _cmd_test,
    "dev": _cmd_dev,
    "uninstall": _cmd_uninstall,
    "repair": _cmd_repair,
    "init": _cmd_init,
    "doctor": _cmd_doctor,
    "clean": _cmd_clean,
    "reference": _cmd_reference,
    "schema": _cmd_schema,
    "docs": _cmd_docs,
}


def _main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = _COMMAND_HANDLERS.get(args.command)
    if handler is None:
        return 1
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
