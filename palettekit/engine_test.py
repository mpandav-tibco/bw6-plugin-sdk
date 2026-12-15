"""``palettekit test`` - run a descriptor's demo BW application through the engine.

The demo BW application lives next to the descriptor (``demo.appDir``). This
module turns its ``.bwt`` tests into the ``TestSuiteDTO`` XML accepted by the
BW engine, then either launches the headless engine or prints Maven/Studio
instructions when no engine is available.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import manifest as manifestlib
from .engine_discovery import discover_bw_projects
from .engine_suite import write_suite_xml


def find_demo_projects(demo_dir: Path) -> tuple[Path | None, Path | None]:
    """Return ``(module, application)`` BW projects under *demo_dir*."""
    module = None
    application = None
    for project in discover_bw_projects(Path(demo_dir)):
        headers = manifestlib.headers(project)
        if manifestlib.get(headers, "TIBCO-BW-ApplicationModule"):
            module = module or project
        elif manifestlib.get(headers, "TIBCO-BW-Application"):
            application = application or project
    return module, application


def _version(project: Path) -> str:
    return manifestlib.version(project) or "1.0.0.qualifier"


def _app_version(version: str) -> str:
    parts = version.split(".")
    return ".".join(parts[:2]) if len(parts) >= 2 else version


def _name(project: Path) -> str:
    return manifestlib.symbolic_name(project) or project.name


def collect_bwt_files(module: Path) -> list[Path]:
    tests_dir = Path(module) / "Tests"
    return sorted(tests_dir.glob("*.bwt")) if tests_dir.is_dir() else []


def build_demo_suite(module: Path, application: Path, out: Path) -> Path | None:
    """Generate the engine test-suite XML for the demo app's ``.bwt`` files."""
    bwt_files = collect_bwt_files(module)
    if not bwt_files:
        return None
    module_version = _version(module)
    return write_suite_xml(
        bwt_files, Path(out),
        module_name=_name(module),
        module_version=module_version,
        app_name=_name(application),
        app_version=_app_version(_version(application)),
    )


def instructions(descriptor: Path, suite: Path | None, bw_home: Path | None) -> str:
    """Human-readable fallback when the headless engine cannot be launched."""
    suite_line = str(suite) if suite else "(no .bwt tests found)"
    bw_line = str(bw_home) if bw_home else "<BW_HOME>"
    return "\n".join([
        "[palettekit] headless engine is not available (no BW installation detected).",
        "The demo test suite was still prepared:",
        f"  suite: {suite_line}",
        "",
        "Run it with one of:",
        f"  palettekit engine --bw-home {bw_line} --workspace <studio-workspace> --studio-launch \\",
        f"      --app <demo-app-dir>/<Module> --app <demo-app-dir>/<Application> --suite-xml {suite_line}",
        "",
        "  Maven (from the demo application parent project):",
        "    mvn bw:bwtest",
        "",
        "  Business Studio: import the demo projects, right-click the .bwt test,",
        "  'Run As > BW Unit Test'.",
        f"  descriptor: {descriptor}",
    ])


def _has_content(path: Path) -> bool:
    path = Path(path)
    if not path.exists():
        return False
    return any(path.iterdir()) if path.is_dir() else True


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def _swap_directory(staging: Path, target: Path, *, force: bool) -> None:
    """Move *staging* to *target*, replacing an existing directory safely.

    The old directory is kept as a backup until the new one is in place, so a
    failed swap never loses the previous demo application.
    """
    if not target.exists():
        staging.rename(target)
        return
    if _has_content(target) and not force:
        raise FileExistsError(f"refusing to replace existing {target}")
    backup = target.parent / f".{target.name}.backup"
    if backup.exists():
        _remove(backup)
    target.rename(backup)
    try:
        staging.rename(target)
    except BaseException:
        backup.rename(target)
        raise
    _remove(backup)


def _generate_demo(*, model, out: Path, bw_home: Path | None,
                   demo_dir: Path | None, demo_export: bool,
                   bwdesign_timeout: int, dry_run: bool,
                   force: bool = False) -> tuple[int, Path | None]:
    """Create the demo BW app with bwdesign. Returns ``(exit_code, demo_dir)``.

    Unless *demo_dir* is given explicitly the app is generated under
    ``<out>/demo-bwapp`` (never in the descriptor's source-tree
    ``demo.appDir``).  Projects are built in a temporary directory and only
    swapped into place after a successful run; an existing application is
    only replaced with *force*.
    """
    from .bwdesign import (
        console_commands,
        demo_app_from_descriptor,
        find_bwdesign,
        materialize_demo_app,
        palette_link_for,
        tail,
    )

    app = demo_app_from_descriptor(model)
    target = Path(demo_dir) if demo_dir is not None else Path(out) / "demo-bwapp"
    export_to = (Path(out) / "ear") if demo_export else None
    try:
        commands = console_commands(app, validate=True, export_to=export_to)
    except ValueError as ex:
        print(f"[palettekit] cannot generate the demo application: {ex}")
        return 2, None
    if dry_run:
        print("[palettekit] bwdesign console commands:")
        for command in commands:
            print(f"  {command}")
        print("[palettekit] activity properties and inputs are configured "
              "in the generated .bwp before validation")
        return 0, target

    if bw_home is None:
        print("[palettekit] --generate-demo needs a BW installation (--bw-home or BW_HOME)")
        return 2, None
    bwdesign = find_bwdesign(bw_home)
    if bwdesign is None:
        print(f"[palettekit] bwdesign not found under {bw_home}")
        return 2, None
    if palette_link_for(bw_home, model.palette.name) is None:
        print(f"[palettekit] palette {model.palette.name!r} is not installed in "
              f"Business Studio under {bw_home}")
        print("[palettekit] install it first with `palettekit install` "
              "(bwdesign cannot resolve the activity type otherwise)")
        return 2, None

    if _has_content(target) and not force:
        print(f"[palettekit] refusing to replace existing demo application: {target}")
        print("[palettekit] pass --force to overwrite it")
        return 1, None

    if export_to is not None:
        export_to.mkdir(parents=True, exist_ok=True)

    workspace = Path(out) / "bwdesign-workspace"
    print(f"[palettekit] creating demo BW application with bwdesign: {bwdesign}")
    print(f"[palettekit] bwdesign workspace: {workspace}")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}.", dir=str(target.parent)))
    try:
        build = materialize_demo_app(
            app, workspace, bwdesign, destination=staging,
            timeout=bwdesign_timeout, validate=True, export_to=export_to)
        if not build.ok:
            print("[palettekit] bwdesign did not create a usable demo application")
            if build.console.timed_out:
                print(f"[palettekit] bwdesign timed out after {bwdesign_timeout}s")
            for error in build.console.errors[:20]:
                print(f"  {error}")
            print(tail(build.console.output))
            return 1, None
        _swap_directory(staging, target, force=force)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    print(f"[palettekit] demo BW application: {target}")
    if build.ear is not None:
        print(f"[palettekit] exported EAR: {build.ear}")
    return 0, target


@dataclass(frozen=True)
class _DemoProjects:
    demo_dir: Path
    module: Path
    application: Path


def _generated_demo(*, model: Any, out: Path, bw_home: Path | None, demo_dir: Path | None,
                    demo_export: bool, bwdesign_timeout: int, dry_run: bool,
                    force: bool) -> tuple[int | None, Path | None]:
    """Generate the demo app; returns ``(early_exit_code, demo_dir)``."""
    # demo.appDir is only a read location: generation defaults to
    # <out>/demo-bwapp unless --demo-dir was passed explicitly.
    explicit_demo = Path(demo_dir).expanduser().resolve() if demo_dir else None
    rc, generated = _generate_demo(
        model=model, out=out, bw_home=bw_home, demo_dir=explicit_demo,
        demo_export=demo_export, bwdesign_timeout=bwdesign_timeout,
        dry_run=dry_run, force=force)
    if rc != 0:
        return rc, None
    if dry_run:
        return 0, None
    return None, generated


def _resolve_demo(*, model: Any, out: Path, bw_home: Path | None, demo_dir: Path | None,
                  demo_export: bool, bwdesign_timeout: int, dry_run: bool,
                  generate_demo: bool, force: bool) -> tuple[int | None, Path | None]:
    """Return ``(early_exit_code, demo_dir)`` for the requested demo app."""
    if generate_demo:
        return _generated_demo(
            model=model, out=out, bw_home=bw_home, demo_dir=demo_dir,
            demo_export=demo_export, bwdesign_timeout=bwdesign_timeout,
            dry_run=dry_run, force=force)
    demo = Path(demo_dir).expanduser().resolve() if demo_dir else model.demo_app_dir
    return None, demo


def _load_demo_projects(demo: Path | None, descriptor: Path) -> _DemoProjects | int:
    """Validate *demo* and find its projects, or return an exit code to stop with."""
    if not demo or not Path(demo).is_dir():
        print(f"[palettekit] {descriptor} has no demo.appDir (or it does not exist)")
        return 2
    demo_dir = Path(demo)
    module, application = find_demo_projects(demo_dir)
    if module is None or application is None:
        print(f"[palettekit] could not find a BW module + application under {demo_dir}")
        return 2
    return _DemoProjects(demo_dir=demo_dir, module=module, application=application)


def _select_suite(*, module: Path, application: Path, out: Path,
                  suite_xml: Path | None) -> tuple[int | None, Path | None]:
    """Build/select the suite XML and print the demo/suite lines."""
    suite = Path(suite_xml).expanduser() if suite_xml else build_demo_suite(
        module, application, Path(out) / "test-suite.xml")
    if suite and not suite.exists():
        print(f"[palettekit] suite XML not found: {suite}")
        return 2, None
    print(f"[palettekit] demo module: {module}")
    print(f"[palettekit] demo application: {application}")
    if suite:
        print(f"[palettekit] test suite: {suite}")
    return None, suite


def _bw_relative_home(bw_home: Path, descriptor: Path,
                      suite: Path | None) -> tuple[int | None, str]:
    """Return ``(early_exit_code, bw_home_relative_to_tibco)``."""
    from .bwinstall import bw_dir

    try:
        bw = bw_dir(bw_home)
    except SystemExit as ex:
        print(f"[palettekit] {ex}")
        print(instructions(descriptor, suite, bw_home))
        return 0, ""
    try:
        return None, str(bw.relative_to(bw_home))
    except ValueError:
        return None, str(bw)


def _build_engine_argv(bw_home: Path, bw_rel: str, port: int, timeout: int,
                       projects: _DemoProjects, workspace: Path | None,
                       suite: Path | None, report_out: Path | None) -> list[str]:
    argv = ["engine", "--tibco-home", str(bw_home), "--bw-home", bw_rel,
            "--port", str(port), "--timeout", str(timeout),
            "--app", str(projects.module), "--app", str(projects.application)]
    if workspace:
        argv += ["--workspace", str(Path(workspace).expanduser()), "--source", "studio"]
    if suite:
        argv += ["--suite-xml", str(suite)]
    if report_out:
        argv += ["--report-out", str(Path(report_out).expanduser())]
    return argv


def run_test_command(*, descriptor: Path, out: Path, bw_home: Path | None,
                     workspace: Path | None = None, port: int = 8090,
                     timeout: int = 300, suite_xml: Path | None = None,
                     report_out: Path | None = None, dry_run: bool = False,
                     generate_demo: bool = False, demo_dir: Path | None = None,
                     demo_export: bool = False,
                     bwdesign_timeout: int = 900,
                     force: bool = False) -> int:
    """Implementation of ``palettekit test``. Returns a process exit code."""
    from . import engine as engine_module

    descriptor = Path(descriptor).expanduser().resolve()
    model = descriptor_model(descriptor)
    early, demo = _resolve_demo(
        model=model, out=Path(out),
        bw_home=Path(bw_home) if bw_home is not None else None,
        demo_dir=demo_dir, demo_export=demo_export,
        bwdesign_timeout=bwdesign_timeout, dry_run=dry_run,
        generate_demo=generate_demo, force=force)
    if early is not None:
        return early
    projects = _load_demo_projects(demo, descriptor)
    if isinstance(projects, int):
        return projects
    early, suite = _select_suite(
        module=projects.module, application=projects.application,
        out=Path(out), suite_xml=suite_xml)
    if early is not None:
        return early

    if bw_home is None or dry_run:
        print(instructions(descriptor, suite, bw_home))
        return 0

    bw_home_path = Path(bw_home).expanduser().resolve()
    early, bw_rel = _bw_relative_home(bw_home_path, descriptor, suite)
    if early is not None:
        return early
    argv = _build_engine_argv(bw_home_path, bw_rel, port, timeout, projects,
                              workspace, suite, report_out)
    return engine_module.main(argv)


def descriptor_model(path: Path):
    from .descriptor import load
    return load(Path(path))
