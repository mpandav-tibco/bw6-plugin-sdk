"""Locate and run the headless ``bwdesign`` console for demo applications."""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from ..bwinstall import bw_dir
from ..cli_process import terminate_process_group
from .model import BwDesignResult, DemoApp, DemoBuild
from .process import (
    configure_demo_process,
    console_commands,
    console_script,
    console_value,
)

#: Console option that selects an Eclipse workspace.
WORKSPACE_OPTION = "-data"

_ANSI = re.compile(r"\x1b\[[0-9;]*m")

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
    # The launcher runs from its own bin directory, so a relative -data
    # would resolve there and collide across runs; always pass absolute.
    workspace = Path(os.path.abspath(str(workspace)))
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


def _combine_results(first: BwDesignResult,
                     second: BwDesignResult) -> BwDesignResult:
    return BwDesignResult(
        returncode=second.returncode,
        output=(first.output or "") + (second.output or ""),
        errors=first.errors + second.errors,
        timed_out=first.timed_out or second.timed_out,
        workspace=second.workspace or first.workspace,
    )


def _clear_stale_projects(workspace: Path, app: DemoApp) -> None:
    """Remove a previous run's same-named projects from the throw-away workspace.

    The Eclipse ``.metadata`` is cleared too: it remembers the projects, and a
    re-run would otherwise fail with "Project with same name already exists".
    """
    metadata = workspace / ".metadata"
    if metadata.is_dir():
        shutil.rmtree(metadata)
    for stale in (workspace / app.name, workspace / app.application):
        if stale.is_dir():
            shutil.rmtree(stale)
        elif stale.exists():
            stale.unlink()


def _followup_commands(app: DemoApp, *, validate: bool,
                       export_to: Path | None) -> list[str]:
    """Console commands for the second session (validate and/or export)."""
    followups = []
    if validate:
        followups.append(f"system:validate {app.name}")
    if export_to is not None:
        followups.append(
            f"system:export -e {app.application} {console_value(export_to)}")
    return followups


def _run_followups(app: DemoApp, workspace: Path, bwdesign: Path,
                   followups: list[str], *, timeout: float) -> BwDesignResult:
    """Configure the generated process, then run the follow-up commands.

    A validation session can deadlock in Eclipse's job manager
    ("Compacting resource model"); one retry clears it, and a clean retry
    replaces the hung attempt (which produced no output).
    """
    configure_demo_process(app, workspace / app.name)
    # Resolve through the package so patching palettekit.bwdesign.run_console
    # intercepts this call.
    from . import run_console as package_run_console

    result = package_run_console(bwdesign, followups, workspace, timeout=timeout)
    if not result.timed_out:
        return result
    retry = package_run_console(bwdesign, followups, workspace, timeout=timeout)
    if not retry.timed_out and not retry.errors and retry.returncode == 0:
        return retry
    return _combine_results(result, retry)


def _copy_outputs(app: DemoApp, workspace: Path, destination: Path | None,
                  export_to: Path | None, *,
                  replace: bool) -> tuple[Path | None, Path | None, Path | None]:
    """Copy the created projects to *destination*; return module, application, EAR."""
    module_path = workspace / app.name
    application_path = workspace / app.application
    module = module_path if module_path.is_dir() else None
    application = application_path if application_path.is_dir() else None
    if destination is not None:
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        if module is not None:
            module = _copy_project(module, destination, replace=replace)
        if application is not None:
            application = _copy_project(application, destination, replace=replace)
    ear = None
    if export_to is not None and Path(export_to).is_dir():
        ears = sorted(Path(export_to).glob("*.ear"))
        ear = ears[-1] if ears else None
    return module, application, ear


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

    Creation and validation run as two console sessions in the same
    workspace: properties and inputs are written into the generated ``.bwp``
    between them, because the headless console cannot configure activities.
    """
    workspace = Path(workspace)
    _clear_stale_projects(workspace, app)
    commands = tuple(console_commands(app))
    # Resolve through the package so patching palettekit.bwdesign.run_console
    # intercepts this call.
    from . import run_console as package_run_console

    console = package_run_console(bwdesign, commands, workspace, timeout=timeout)
    followups = _followup_commands(app, validate=validate, export_to=export_to)
    if followups:
        result = _run_followups(app, workspace, bwdesign, followups,
                                timeout=timeout)
        console = _combine_results(console, result)
        commands += tuple(followups)
    module, application, ear = _copy_outputs(
        app, workspace, destination, export_to, replace=replace)
    return DemoBuild(
        app=app,
        console=console,
        commands=commands,
        workspace=workspace,
        module=module,
        application=application,
        destination=destination,
        ear=ear,
    )


def tail(text: str, lines: int = 40) -> str:
    """Last *lines* of console output, for error messages."""
    return "\n".join((text or "").splitlines()[-lines:])
