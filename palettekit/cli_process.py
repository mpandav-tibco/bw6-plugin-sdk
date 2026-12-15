"""Shared helpers for launching the PaletteKit CLI in a child process.

Both the designer UI (background jobs) and the MCP server (synchronous tool
calls) run the same CLI entry point with the same ``PYTHONPATH`` bootstrap.
Keeping that knowledge in one place means the two front ends cannot drift
apart, and one place owns how a whole child process tree is terminated.
"""
from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def package_root() -> Path:
    """Directory that must be on ``PYTHONPATH`` for ``import palettekit``."""
    return Path(__file__).resolve().parent.parent


def cli_environment() -> dict[str, str]:
    """Environment for a CLI child: inherit ours, with the package root first."""
    env = dict(os.environ)
    root = str(package_root())
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = root + (os.pathsep + existing if existing else "")
    return env


def cli_command(argv: Sequence[str]) -> list[str]:
    """Interpreter command line that runs ``palettekit.cli.main(argv)``."""
    return [
        sys.executable, "-c",
        "import sys; from palettekit.cli import main; sys.exit(main(sys.argv[1:]))",
        *argv,
    ]


def spawn_cli(argv: Sequence[str], cwd: str | Path, **options: Any) -> subprocess.Popen:
    """Start the CLI in its own session so the whole process tree can be killed.

    ``start_new_session`` makes the child a process-group leader; every process
    it starts (Maven, the BW engine, ...) inherits that group.
    """
    defaults: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "errors": "replace",
        "start_new_session": True,
    }
    defaults.update(options)
    return subprocess.Popen(cli_command(argv), cwd=str(cwd), env=cli_environment(),
                            **defaults)


def terminate_process_group(proc: subprocess.Popen) -> None:
    """Kill ``proc`` and every process it started (Maven, the BW engine, ...).

    The child is spawned with ``start_new_session=True``, so its pid is also the
    process-group id. Signalling the group (rather than just the direct child)
    is what stops grandchildren from surviving a timeout.
    """
    if os.name == "posix":
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(proc.pid, signal.SIGKILL)  # type: ignore[attr-defined]  # POSIX only (guarded by the os.name check above)
        return
    # Windows has no process-group signal; taskkill /T walks the tree instead.
    if proc.poll() is None:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=False)
        except OSError:
            proc.kill()


@dataclass
class ProcessResult:
    """Outcome of :func:`run_cli_process`."""

    exit_code: int | None
    output: str
    timed_out: bool = False
    cancelled: bool = False


def run_cli_process(argv: Sequence[str], cwd: str | Path, timeout: int | float,
                    cancel=None, poll_interval: float = 0.2) -> ProcessResult:
    """Run the CLI to completion, killing the whole group on timeout/cancel.

    ``cancel`` is an optional ``threading.Event`` polled while the child runs,
    so an MCP ``notifications/cancelled`` stops the work instead of being
    ignored. Output is captured from stdout and stderr combined.
    """
    proc = spawn_cli(argv, cwd)
    deadline = time.monotonic() + timeout
    try:
        while True:
            if cancel is not None and cancel.is_set():
                terminate_process_group(proc)
                return ProcessResult(None, _drain(proc), cancelled=True)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                terminate_process_group(proc)
                return ProcessResult(None, _drain(proc), timed_out=True)
            try:
                output, _ = proc.communicate(timeout=min(poll_interval, remaining))
                return ProcessResult(proc.returncode, output or "")
            except subprocess.TimeoutExpired:
                continue
    finally:
        if proc.poll() is None:  # an unexpected exception must not leak the tree
            terminate_process_group(proc)
            _drain(proc)


def _drain(proc: subprocess.Popen) -> str:
    """Collect whatever the (killed) process wrote and reap it."""
    for _ in range(2):
        try:
            output, _ = proc.communicate(timeout=5)
            return output or ""
        except subprocess.TimeoutExpired:
            proc.kill()
    # A pipe held open by something we could not kill must not hang the server.
    if proc.stdout is not None:
        with contextlib.suppress(OSError):
            proc.stdout.close()
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(timeout=5)
    return ""
