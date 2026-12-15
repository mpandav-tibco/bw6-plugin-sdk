"""Process control helpers for the headless BW engine."""

from __future__ import annotations

import contextlib
import http.client
import queue
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

READY_TOKEN = "TIBCO-THOR-FRWK-300006"
READY_TEXT = "Started BW Application"
IMPAIRED_TOKEN = "TIBCO-THOR-FRWK-300019"


def eprint(*a):
    print(*a, file=sys.stderr)


def classify_engine_line(line: str, app_names: list[str] | None = None) -> str | None:
    """Classify one engine log line.

    Returns ``"ready"`` when the application-ready marker matches (all
    applications when *app_names* is empty), ``"started-other"`` when another
    application started, ``"impaired"`` for the impaired marker, else ``None``.
    """
    if READY_TOKEN in line and READY_TEXT in line:
        if not app_names or any(name in line for name in app_names):
            return "ready"
        return "started-other"
    if IMPAIRED_TOKEN in line and "impaired" in line.lower():
        return "impaired"
    return None


def _pump_output(proc: subprocess.Popen, lines: queue.Queue[str | None],
                 log_path: Path | None) -> None:
    """Read engine stdout forever, tee it to the log and feed the queue.

    Runs in a daemon thread so the main thread can apply a real timeout while
    the JVM keeps the pipe open, and keeps draining after readiness so the
    engine never blocks on a full pipe.
    """
    with (open(log_path, "w", encoding="utf-8") if log_path else contextlib.nullcontext()) as log_f:
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                if log_f:
                    log_f.write(line)
                    log_f.flush()
                lines.put(line)
        except Exception as exc:  # noqa: BLE001 - engine output pump thread boundary: log and signal EOF in finally
            eprint(f"[palettekit] warning: could not read engine output: {type(exc).__name__}: {exc}")
        finally:
            if log_f:
                log_f.close()
            lines.put(None)


def wait_for_ready_app(proc: subprocess.Popen, timeout_seconds: float,
                       app_names: list[str] | None = None,
                       log_path: Path | None = None):
    """Wait for *app_names* to be ready, streaming output and writing *log_path*.

    Returns ``(ready, impaired, ready_line, impaired_line)``. The timeout is in
    seconds and is enforced even when the JVM stays alive without printing.
    """
    lines: queue.Queue[str | None] = queue.Queue()
    threading.Thread(target=_pump_output, args=(proc, lines, log_path),
                     name="palettekit-engine-log", daemon=True).start()
    deadline = time.time() + timeout_seconds
    ready = False
    impaired = False
    ready_line = ""
    impaired_line = ""
    while True:
        remaining = deadline - time.time()
        if remaining <= 0:
            return ready, impaired, ready_line, impaired_line
        try:
            line = lines.get(timeout=min(0.5, remaining))
        except queue.Empty:
            if proc.poll() is not None and lines.empty():
                return ready, impaired, ready_line, impaired_line
            continue
        if line is None:
            return ready, impaired, ready_line, impaired_line
        sys.stdout.write(line)
        sys.stdout.flush()
        kind = classify_engine_line(line, app_names)
        if kind == "ready":
            return True, impaired, line.strip(), impaired_line
        if kind == "impaired":
            impaired = True
            impaired_line = line.strip()


def wait_for_ready(proc: subprocess.Popen, timeout_minutes: float):
    """Wait for any BW application to be ready (backwards-compatible wrapper)."""
    ready, impaired, _ready_line, _impaired_line = wait_for_ready_app(
        proc, timeout_minutes * 60)
    return ready, impaired


def run_osgi_command(port: int, command: str):
    url = f"http://localhost:{port}/bw/framework.json/osgi?command={urllib.parse.quote(command)}"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            print(body)
            return 0, body
    except (OSError, ValueError, http.client.HTTPException) as e:
        eprint(f"OSGi command '{command}' failed: {type(e).__name__}: {e}")
        return 1, f"{type(e).__name__}: {e}"


def fetch_osgi(port: int, command: str, timeout: float = 10) -> str | None:
    """Run an OSGi console command over HTTP and return its output (None on error).

    Unlike ``run_osgi_command`` this is quiet, so it is safe to use while
    diagnosing a failed start.
    """
    url = f"http://localhost:{port}/bw/framework.json/osgi?command={urllib.parse.quote(command)}"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except (OSError, ValueError, http.client.HTTPException):
        return None  # quiet diagnostic probe: any failure reads as "not reachable"


def summarize_applications(la_output: str) -> list[str]:
    """Reduce the ``la`` command output to ``name: state (detail)`` lines."""
    lines = [ln.rstrip() for ln in la_output.splitlines()]
    out: list[str] = []
    name = state = None
    for i, line in enumerate(lines):
        key, _, value = line.partition(":")
        key = key.strip()
        if key == "Name" and value.strip():
            name, state = value.strip(), None
        elif key == "State" and name and state is None:
            state = value.strip()
            detail = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if detail and ":" in detail:  # next line is another field, not a detail
                detail = ""
            out.append(f"{name}: {state}" + (f" ({detail})" if detail else ""))
    return out


def run_tests_via_rest(port: int, suite_file: str | None):
    base = f"http://localhost:{port}/bwut"
    # enable debug (like BWTestRunner)
    try:
        urllib.request.urlopen(base + "/tests/enabledebug", timeout=30).read()
    except (OSError, ValueError, http.client.HTTPException) as e:
        eprint(f"enabledebug failed: {type(e).__name__}: {e}")

    if not suite_file:
        print("No --suite-xml provided; skipping /tests/runtest call (engine is up).")
        return 0, None
    payload = Path(suite_file).read_bytes()
    req = urllib.request.Request(base + "/tests/runtest", data=payload,
                                 headers={"Content-Type": "application/xml"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            return 0, body
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        eprint(f"runtest failed: HTTP {e.code}: {body[:4000]}")
        return 2, body
    except (OSError, ValueError, http.client.HTTPException) as e:
        eprint(f"runtest failed: {type(e).__name__}: {e}")
        return 2, f"{type(e).__name__}: {e}"
