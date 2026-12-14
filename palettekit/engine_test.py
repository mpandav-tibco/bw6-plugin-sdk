"""``palettekit test`` - run a descriptor's demo BW application through the engine.

The demo BW application lives next to the descriptor (``demo.appDir``). This
module turns its ``.bwt`` tests into the ``TestSuiteDTO`` XML accepted by the
BW engine, then either launches the headless engine or prints Maven/Studio
instructions when no engine is available.
"""

from __future__ import annotations

from pathlib import Path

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


def run_test_command(*, descriptor: Path, out: Path, bw_home: Path | None,
                     workspace: Path | None = None, port: int = 8090,
                     timeout: int = 300, suite_xml: Path | None = None,
                     report_out: Path | None = None, dry_run: bool = False) -> int:
    """Implementation of ``palettekit test``. Returns a process exit code."""
    from . import engine as engine_module
    from .bwinstall import bw_dir

    descriptor = Path(descriptor).expanduser().resolve()
    demo_dir = getattr(descriptor_model(descriptor), "demo_app_dir", None)
    if not demo_dir or not Path(demo_dir).is_dir():
        print(f"[palettekit] {descriptor} has no demo.appDir (or it does not exist)")
        return 2
    demo_dir = Path(demo_dir)
    module, application = find_demo_projects(demo_dir)
    if module is None or application is None:
        print(f"[palettekit] could not find a BW module + application under {demo_dir}")
        return 2

    suite = Path(suite_xml).expanduser() if suite_xml else build_demo_suite(module, application, Path(out) / "test-suite.xml")
    if suite and not suite.exists():
        print(f"[palettekit] suite XML not found: {suite}")
        return 2
    print(f"[palettekit] demo module: {module}")
    print(f"[palettekit] demo application: {application}")
    if suite:
        print(f"[palettekit] test suite: {suite}")

    if bw_home is None or dry_run:
        print(instructions(descriptor, suite, bw_home))
        return 0

    bw_home = Path(bw_home).expanduser().resolve()
    try:
        bw = bw_dir(bw_home)
    except SystemExit as ex:
        print(f"[palettekit] {ex}")
        print(instructions(descriptor, suite, bw_home))
        return 0
    try:
        bw_rel = str(bw.relative_to(bw_home))
    except ValueError:
        bw_rel = str(bw)

    argv = ["engine", "--tibco-home", str(bw_home), "--bw-home", bw_rel,
            "--port", str(port), "--timeout", str(timeout),
            "--app", str(module), "--app", str(application)]
    if workspace:
        argv += ["--workspace", str(Path(workspace).expanduser()), "--source", "studio"]
    if suite:
        argv += ["--suite-xml", str(suite)]
    if report_out:
        argv += ["--report-out", str(Path(report_out).expanduser())]
    return engine_module.main(argv)


def descriptor_model(path: Path):
    from .descriptor import load
    return load(Path(path))
