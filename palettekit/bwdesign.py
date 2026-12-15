"""Drive BusinessWorks' own headless design-time console (``bwdesign``).

BW 6 ships ``bwdesign`` - an Eclipse launcher for the design-time product
whose stdin is a small command console (``bwdesign [options] command <args>``).
The console exposes the same project/process/activity operations as Studio::

    system:createBWApplicationModule DemoApp MainProcess 1.0.0
    system:createActivity DemoApp demoapp.MainProcess bw.generalactivities.timer
    system:configureActivity -nv DemoApp demoapp.MainProcess Log message hello
    createTestFolder DemoApp
    createTestSuite DemoApp DemoApp/Tests MainProcessTests.bwts
    createTestFile -process DemoApp demoapp MainProcess.bwt "demoapp.MainProcess"
    system:validate DemoApp
    system:export -e DemoApp.application /tmp/out

PaletteKit uses that console instead of hand-writing ``.bwp``/``.bwt`` XML:
this module turns a descriptor (plus the activity metadata the SDK already
knows) into a console script, runs it in a throw-away Eclipse workspace and
collects the generated BW projects.

Everything here is optional: :func:`find_bwdesign` returns ``None`` when BW is
not installed, and callers fall back to the pre-built demo application.
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .bwinstall import bw_dir
from .cli_process import terminate_process_group

#: Built-in Timer starter used when the palette has no starter of its own.
TIMER_ACTIVITY_TYPE_ID = "bw.generalactivities.timer"

#: Console option that selects an Eclipse workspace.
WORKSPACE_OPTION = "-data"

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

#: Launcher name suffixes, most platform-appropriate first.
_WINDOWS_SUFFIXES = (".exe", ".bat", ".cmd", "")
_POSIX_SUFFIXES = ("", ".exe", ".bat", ".cmd")

#: Console lines that mark a failed command.  BW mixes ``[ERROR]`` with
#: log4j-style ``ERROR``/``SEVERE`` prefixes and Eclipse ``!ENTRY`` records.
_ERROR_MARKERS = re.compile(
    r"\[(?:ERROR|SEVERE|FATAL)\]"         # [ERROR] ... anywhere on the line
    r"|^\s*(?:ERROR|SEVERE|FATAL)\b"      # ERROR com.tibco... / SEVERE: ...
    r"|^\s*!ENTRY\b.*\s4\s+\d+\s+\d+"     # Eclipse log entry, severity 4 (error)
)

#: Plausible input values for the demo activity, by descriptor field type.
_SAMPLE_VALUES = {
    "string": "value",
    "password": "secret",
    "int": "1",
    "integer": "1",
    "long": "1",
    "short": "1",
    "boolean": "true",
    "bool": "true",
    "decimal": "1.0",
    "double": "1.0",
    "float": "1.0",
    "date": "2024-01-01",
    "datetime": "2024-01-01T00:00:00Z",
    "time": "00:00:00",
    "anyuri": "http://example.com",
    "file": "file.txt",
}

_COMPOSITE_TYPES = {"object", "array"}


# ---------------------------------------------------------------------------
# Metadata model
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DemoActivity:
    """One activity the demo process should contain.

    ``type_id`` is the BW activity QName (``bw.<palette>.<activity>``), the
    same value the generated design plugin registers.  ``properties`` are
    activity configuration attributes (the Studio General/Advanced tabs) and
    ``inputs`` are input binding nodes.
    """

    name: str
    type_id: str
    kind: str = "sync"  # starter | signalin | sync | async
    properties: tuple[tuple[str, str], ...] = ()
    inputs: tuple[tuple[str, str], ...] = ()
    outputs: tuple[str, ...] = ()
    #: Add a mock input file for a starter activity (``addInput``).  Off by
    #: default: BW 6.12's console addInput/addAssertion commands fail in a
    #: headless workspace on some builds, so this stays opt-in.
    test_input: bool = False
    #: Activity display names to add an output assertion for in the .bwt.
    test_assertions: tuple[str, ...] = ()

    @property
    def is_starter(self) -> bool:
        # A Signal-In is a process starter too: it starts the process, so the
        # demo process needs no Timer in front of it.
        return self.kind in ("starter", "signalin")


@dataclass(frozen=True)
class DemoApp:
    """A BW application/module pair the console should create."""

    name: str                       # module name; application is <name>.application
    palette_name: str = ""
    process: str = "MainProcess"
    package: str = ""               # defaults to name.lower()
    version: str = "1.0.0"
    activities: tuple[DemoActivity, ...] = ()
    test_suite: str = "MainProcessTests"
    test_file: str = "MainProcess"
    create_tests: bool = True

    @property
    def application(self) -> str:
        return f"{self.name}.application"

    @property
    def process_qname(self) -> str:
        return f"{self.package or self.name.lower()}.{self.process}"


@dataclass(frozen=True)
class BwDesignResult:
    """Outcome of one ``bwdesign`` console run."""

    returncode: int | None
    output: str
    errors: tuple[str, ...] = ()
    timed_out: bool = False
    workspace: Path | None = None

    @property
    def ok(self) -> bool:
        return (not self.timed_out and self.returncode == 0 and not self.errors)


@dataclass(frozen=True)
class DemoBuild:
    """Outcome of materialising a :class:`DemoApp` with ``bwdesign``."""

    app: DemoApp
    console: BwDesignResult
    commands: tuple[str, ...]
    workspace: Path
    module: Path | None = None
    application: Path | None = None
    destination: Path | None = None
    ear: Path | None = None

    @property
    def ok(self) -> bool:
        return self.console.ok and self.module is not None and self.application is not None


# ---------------------------------------------------------------------------
# Descriptor -> metadata
# ---------------------------------------------------------------------------

def activity_type_id(palette_name: str, activity_name: str) -> str:
    """BW activity QName for a generated palette activity.

    Mirrors the generated ``plugin.xml``:
    ``bw.<palette.name.lower()>.<activity.name.lower()>``.
    """
    return f"bw.{palette_name.lower()}.{activity_name.lower()}"


def micro_version(version: str) -> str:
    """Normalise a descriptor version to the ``major.minor.micro`` the console wants."""
    parts = [p for p in str(version).split(".") if p]
    while len(parts) < 3:
        parts.append("0")
    return ".".join(parts[:3])


def sample_value(type_name: str, default: str = "") -> str:
    """A deterministic demo value for a descriptor field/property type."""
    if default not in ("", None):
        return str(default)
    return _SAMPLE_VALUES.get(str(type_name or "string").lower(), "value")


def _simple_inputs(fields) -> tuple[tuple[str, str], ...]:
    """Input nodes the console can set with one ``-nv`` each.

    Repeating/complex nodes are skipped: ``configureActivity`` cannot fill a
    complex element from one value, and setting sibling leaves of the same
    repeating parent overwrites each other in the console's mapping model.
    """
    values = []
    for field in fields or ():
        if str(field.type or "string").lower() in _COMPOSITE_TYPES:
            continue
        values.append((field.name, sample_value(field.type, field.default)))
    return tuple(values)


def demo_app_from_descriptor(descriptor, *, name: str | None = None,
                             create_tests: bool = True) -> DemoApp:
    """Build the console metadata for ``descriptor``.

    The descriptor is the SDK's activity metadata source: palette/activity
    names give the QName, ``kind`` says starter vs activity, properties and
    input fields give the values to configure.
    """
    activities = []
    for activity in descriptor.activities:
        activities.append(DemoActivity(
            name=activity.name,
            type_id=activity_type_id(descriptor.palette.name, activity.name),
            kind=activity.kind,
            properties=tuple(
                (prop.name, sample_value(prop.type, prop.default))
                for prop in activity.properties
            ),
            inputs=_simple_inputs(activity.input),
            outputs=tuple(field.name for field in activity.output),
        ))
    return DemoApp(
        name=name or f"{descriptor.palette.name}Demo",
        palette_name=descriptor.palette.name,
        version=descriptor.palette.version,
        activities=tuple(activities),
        create_tests=create_tests,
    )


# ---------------------------------------------------------------------------
# Console script construction
# ---------------------------------------------------------------------------

def console_value(value: object) -> str:
    """Quote a console argument the way the BW command parser expects.

    Control characters (newlines, tabs, ...) are rejected: the console reads
    one command per line, so a quoted newline would start a new command and
    let descriptor values inject console commands.
    """
    text = str(value)
    if _CONTROL_CHARS.search(text):
        raise ValueError(
            f"console value contains a control character: {text!r}")
    if not any(ch.isspace() or ch in "\"'" for ch in text):
        return text
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _ordered_activities(app: DemoApp) -> list[DemoActivity]:
    """Starter first, then the rest in descriptor order."""
    activities = list(app.activities)
    starter = next((a for a in activities if a.is_starter), None)
    if starter is None:
        return activities
    return [starter] + [a for a in activities if a is not starter]


def console_commands(app: DemoApp, *, tests: bool | None = None,
                     validate: bool = False,
                     export_to: str | Path | None = None) -> list[str]:
    """The ``bwdesign`` console script for *app* (one command per line)."""
    qname = app.process_qname
    commands = [
        f"system:createBWApplicationModule {app.name} {app.process} {micro_version(app.version)}"
    ]
    previous: str | None = None
    ordered = _ordered_activities(app)
    if not ordered or not ordered[0].is_starter:
        commands.append(f"system:createActivity {app.name} {qname} {TIMER_ACTIVITY_TYPE_ID}")
        previous = "Timer"
    for activity in ordered:
        commands.append(f"system:createActivity {app.name} {qname} {activity.type_id}")
        if previous is not None:
            commands.append(
                f"system:linkActivity -c {app.name} {qname} {previous} {activity.name}")
        previous = activity.name
        for attribute, value in activity.properties:
            commands.append(
                f"system:configureActivity -v {app.name} {qname} {activity.name} "
                f"{attribute} {console_value(value)}")
        for node, value in activity.inputs:
            commands.append(
                f"system:configureActivity -nv {app.name} {qname} {activity.name} "
                f"{node} {console_value(value)}")

    if tests if tests is not None else app.create_tests:
        commands += [
            f"createTestFolder {app.name}",
            f"createTestSuite {app.name} {app.name}/Tests {app.test_suite}.bwts",
            (f'createTestFile -process {app.name} {app.package or app.name.lower()} '
             f'{app.test_file}.bwt "{qname}"'),
        ]
        starter = next((a for a in ordered if a.is_starter), None)
        if (starter is not None and starter.test_input
                and starter.type_id != TIMER_ACTIVITY_TYPE_ID):
            commands.append(
                f"addInput {app.name} {app.test_file}.bwt {qname} {starter.name}")
        for activity in ordered:
            for node in activity.test_assertions:
                commands.append(
                    f'addAssertion -process {app.name} {app.package or app.name.lower()} '
                    f'{app.test_file}.bwt "{qname}" {node} activity')

    if validate:
        commands.append(f"system:validate {app.name}")
    if export_to is not None:
        commands.append(
            f"system:export -e {app.application} {console_value(export_to)}")
    return commands


def console_script(commands: Iterable[str]) -> str:
    """Render commands as console stdin, always ending with ``exit``.

    A command containing a control character is rejected rather than split
    into several console commands.
    """
    lines = []
    for command in commands:
        text = str(command).strip()
        if not text:
            continue
        if _CONTROL_CHARS.search(text):
            raise ValueError(
                f"console command contains a control character: {text!r}")
        lines.append(text)
    if not lines or lines[-1] != "exit":
        lines.append("exit")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Running bwdesign
# ---------------------------------------------------------------------------

def launcher_suffixes(platform_name: str | None = None) -> tuple[str, ...]:
    """Launcher suffixes to try, most platform-appropriate first."""
    name = os.name if platform_name is None else platform_name
    return _WINDOWS_SUFFIXES if name == "nt" else _POSIX_SUFFIXES


def find_bwdesign(bw_home: Path) -> Path | None:
    """Locate the ``bwdesign`` launcher under a TIBCO/BW home.

    Accepts both layouts seen in the wild: ``<BW_HOME>/bin/bwdesign`` (the
    product directory) and ``<TIBCO_HOME>/bw/<version>/bin/bwdesign``.  On
    Windows the ``.exe``/``.bat``/``.cmd`` launchers are preferred over an
    extensionless file.
    """
    root = Path(bw_home).expanduser()
    directories: list[Path] = [root / "bin"]
    with contextlib.suppress(SystemExit):
        directories.append(bw_dir(root) / "bin")
    directories += sorted(p for p in root.glob("bw/*/bin") if p.is_dir())
    seen = set()
    for directory in directories:
        if directory in seen:
            continue
        seen.add(directory)
        for suffix in launcher_suffixes():
            candidate = directory / f"bwdesign{suffix}"
            if candidate.is_file():
                return candidate
    return None


def palette_link_for(bw_home: Path, palette_name: str) -> Path | None:
    """The ``ext/palettes/*.link`` entry for *palette_name*, when present."""
    try:
        bw = bw_dir(Path(bw_home).expanduser())
    except SystemExit:
        return None
    links = bw / "ext" / "palettes"
    if not links.is_dir():
        return None
    needle = str(palette_name).lower()
    for link in sorted(links.glob("*.link")):
        try:
            text = link.read_text(errors="ignore")
        except OSError:
            continue
        if needle in link.name.lower() or needle in text.lower():
            return link
    return None


def strip_ansi(text: str) -> str:
    return _ANSI.sub("", text or "")


def error_lines(output: str) -> tuple[str, ...]:
    """Lines the BW console/log marked as errors.

    Recognises ``[ERROR]`` (also ``[SEVERE]``/``[FATAL]``), log4j-style
    ``ERROR``/``SEVERE``/``FATAL`` prefixes and Eclipse ``!ENTRY`` records
    with severity 4.
    """
    return tuple(
        line.strip()
        for line in strip_ansi(output).splitlines()
        if _ERROR_MARKERS.search(line)
    )


def run_console(bwdesign: Path, commands: Sequence[str], workspace: Path, *,
                timeout: float = 900) -> BwDesignResult:
    """Run *commands* through ``bwdesign`` in *workspace*.

    The launcher resolves its ``bwdesign.tra`` relative to the current
    directory, so the child runs from the launcher's own ``bin`` directory.
    The command script and console log are kept in the workspace for debugging.
    """
    bwdesign = Path(bwdesign)
    workspace = Path(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    script = console_script(commands)
    (workspace / "bwdesign-commands.txt").write_text(script, encoding="utf-8")

    argv = [str(bwdesign), WORKSPACE_OPTION, str(workspace), "-silent"]
    proc = subprocess.Popen(
        argv,
        cwd=str(bwdesign.parent),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    )
    timed_out = False
    try:
        output, _ = proc.communicate(script, timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        terminate_process_group(proc)
        try:
            output, _ = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            output, _ = proc.communicate()
    except BaseException:
        terminate_process_group(proc)
        raise

    output = output or ""
    (workspace / "bwdesign-console.log").write_text(output, encoding="utf-8")
    return BwDesignResult(
        returncode=proc.returncode,
        output=output,
        errors=error_lines(output),
        timed_out=timed_out,
        workspace=workspace,
    )


def _copy_project(source: Path, destination: Path, *,
                  replace: bool = False) -> Path:
    target = destination / source.name
    if target.exists():
        if not replace:
            raise FileExistsError(
                f"refusing to replace existing project {target} "
                "(replace=True to overwrite)")
        shutil.rmtree(target)
    shutil.copytree(source, target)
    return target


def materialize_demo_app(app: DemoApp, workspace: Path, bwdesign: Path, *,
                         destination: Path | None = None,
                         timeout: float = 900,
                         validate: bool = True,
                         export_to: Path | None = None,
                         replace: bool = False) -> DemoBuild:
    """Create *app* in a bwdesign workspace and copy the projects out.

    ``destination`` receives the module and ``.application`` project folders.
    An existing same-named project is only replaced with ``replace=True``.
    The console keeps running after a failed command, so the result is only
    ``ok`` when it reported no error lines at all.
    """
    workspace = Path(workspace)
    commands = tuple(console_commands(
        app, validate=validate, export_to=export_to))
    console = run_console(bwdesign, commands, workspace, timeout=timeout)
    module_path = workspace / app.name
    application_path = workspace / app.application
    module = module_path if module_path.is_dir() else None
    application = application_path if application_path.is_dir() else None

    copied_module = copied_application = None
    if destination is not None:
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        if module is not None:
            copied_module = _copy_project(module, destination, replace=replace)
        if application is not None:
            copied_application = _copy_project(application, destination,
                                               replace=replace)

    ear = None
    if export_to is not None and Path(export_to).is_dir():
        ears = sorted(Path(export_to).glob("*.ear"))
        ear = ears[-1] if ears else None

    return DemoBuild(
        app=app,
        console=console,
        commands=commands,
        workspace=workspace,
        module=copied_module or module,
        application=copied_application or application,
        destination=destination,
        ear=ear,
    )


def tail(text: str, lines: int = 40) -> str:
    """Last *lines* of console output, for error messages."""
    return "\n".join((text or "").splitlines()[-lines:])
